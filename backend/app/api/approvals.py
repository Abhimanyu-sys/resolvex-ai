from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.case import Approval, Case, SupplierMessage
from app.models.user import User
from app.schemas.case import ApprovalDecision
from app.services.audit import record_event
from app.services.auth import require_roles


router = APIRouter(prefix="/api", tags=["approvals"])


@router.get("/approvals")
def list_approvals(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "demo", "reviewer")),
):
    approvals = db.query(Approval).order_by(Approval.id.desc()).all()
    return [
        {
            "id": approval.id,
            "case_id": approval.case_id,
            "status": approval.status,
            "proposal": approval.proposal,
            "comment": approval.comment,
            "created_at": approval.created_at,
            "decided_at": approval.decided_at,
        }
        for approval in approvals
    ]


@router.post("/approvals/{approval_id}/decision")
def decide(
    approval_id: int,
    payload: ApprovalDecision,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "demo", "reviewer")),
):
    if payload.decision not in {"approved", "rejected"}:
        raise HTTPException(status_code=422, detail="Decision must be approved or rejected")

    approval = db.get(Approval, approval_id)
    if approval is None:
        raise HTTPException(status_code=404, detail="Approval not found")

    case = db.get(Case, approval.case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Associated case not found")
    if case.status != "AWAITING_HUMAN_APPROVAL":
        raise HTTPException(status_code=409, detail="Case is not awaiting human approval")

    latest_supplier_response = (
        db.query(SupplierMessage)
        .filter_by(case_id=case.id, direction="inbound")
        .order_by(SupplierMessage.id.desc())
        .first()
    )
    if (
        latest_supplier_response is None
        or not latest_supplier_response.body.strip()
        or latest_supplier_response.body.strip() not in approval.proposal
    ):
        raise HTTPException(
            status_code=409,
            detail="Approval is blocked because the proposal does not contain the latest recorded supplier response",
        )

    decided_at = datetime.now(timezone.utc)
    result = db.execute(
        update(Approval)
        .where(Approval.id == approval_id, Approval.status == "pending")
        .values(status=payload.decision, comment=payload.comment, decided_at=decided_at)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Approval has already been decided")

    target_case_status = (
        "APPROVED_PENDING_EXECUTION"
        if payload.decision == "approved"
        else "RESOLUTION_REJECTED"
    )
    case_result = db.execute(
        update(Case)
        .where(
            Case.id == case.id,
            Case.status == "AWAITING_HUMAN_APPROVAL",
        )
        .values(status=target_case_status)
    )
    if case_result.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Case state changed while the approval decision was being recorded",
        )
    record_event(
        db,
        case.id,
        "HUMAN_APPROVAL_DECISION",
        f"Decision: {payload.decision}. Comment: {payload.comment or 'None'}",
        actor=str(current_user.id),
    )
    db.commit()
    db.refresh(case)

    return {
        "approval_id": approval_id,
        "status": payload.decision,
        "case_status": case.status,
        "financial_action_executed": False,
    }
