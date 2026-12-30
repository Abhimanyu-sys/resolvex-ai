from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings

from app.agents.investigation import InvestigationAgent
from app.agents.langgraph_workflow import run_resolution_graph
from app.agents.resolution import ResolutionAgent
from app.agents.supervisor import AgentExecutionInProgress, Supervisor
from app.database.session import get_db
from app.models.case import Approval, Case, CaseEvent, SupplierMessage
from app.models.execution import AgentRun, CaseDocument
from app.models.procurement import GoodsReceipt, PurchaseOrder, Supplier, SupplierInvoice
from app.models.user import User
from app.schemas.case import CaseCreate, CaseOut, SupplierResponse
from app.services.audit import record_event
from app.services.document_intake import extract_document_text, persist_document, validate_document
from app.services.document_intelligence import analyze_document_set
from app.services.auth import require_roles
from app.services.reconciliation import reconcile


router = APIRouter(prefix="/api", tags=["cases"])


@router.post("/cases", response_model=CaseOut, status_code=201)
def create_case(
    payload: CaseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "demo", "operator")),
):
    supplier = db.get(Supplier, payload.supplier_id) if payload.supplier_id else None
    purchase_order = db.get(PurchaseOrder, payload.purchase_order_id) if payload.purchase_order_id else None
    goods_receipt = db.get(GoodsReceipt, payload.goods_receipt_id) if payload.goods_receipt_id else None
    supplier_invoice = db.get(SupplierInvoice, payload.supplier_invoice_id) if payload.supplier_invoice_id else None

    linked_records = (
        (payload.supplier_id, supplier, "Supplier"),
        (payload.purchase_order_id, purchase_order, "Purchase order"),
        (payload.goods_receipt_id, goods_receipt, "Goods receipt"),
        (payload.supplier_invoice_id, supplier_invoice, "Supplier invoice"),
    )
    for record_id, record, label in linked_records:
        if record_id is not None and record is None:
            raise HTTPException(status_code=404, detail=f"{label} not found")

    if supplier and purchase_order and purchase_order.supplier_id != supplier.id:
        raise HTTPException(status_code=422, detail="Purchase order does not belong to the selected supplier")
    if purchase_order and goods_receipt and goods_receipt.purchase_order_id != purchase_order.id:
        raise HTTPException(status_code=422, detail="Goods receipt does not belong to the selected purchase order")
    if supplier and supplier_invoice and supplier_invoice.supplier_id != supplier.id:
        raise HTTPException(status_code=422, detail="Supplier invoice does not belong to the selected supplier")
    if purchase_order and supplier_invoice:
        if supplier_invoice.supplier_id != purchase_order.supplier_id:
            raise HTTPException(status_code=422, detail="Supplier invoice and purchase order belong to different suppliers")
        if supplier_invoice.purchase_order_id is not None and supplier_invoice.purchase_order_id != purchase_order.id:
            raise HTTPException(status_code=422, detail="Supplier invoice does not belong to the selected purchase order")

    case = Case(**payload.model_dump(), status="DOCUMENTS_RECEIVED")
    db.add(case)
    try:
        db.flush()
        record_event(
            db,
            case.id,
            "CASE_CREATED",
            "Case created from structured procurement inputs.",
            actor=str(current_user.id),
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="The case could not be created because a linked record conflicts with existing data")
    db.refresh(case)
    return case


@router.post("/cases/{case_id}/documents", status_code=201)
async def upload_case_document(
    case_id: int,
    document_type: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "demo", "operator")),
):
    case = db.get(Case, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    normalized_type = document_type.strip().lower()
    if normalized_type not in {"purchase_order", "goods_receipt", "supplier_invoice"}:
        raise HTTPException(status_code=422, detail="Document type must be purchase_order, goods_receipt or supplier_invoice")
    content = await file.read(10 * 1024 * 1024 + 1)
    suffix, mime_type = validate_document(file.filename or "document", file.content_type, content)
    extracted_text, extraction_status, extraction_note = extract_document_text(content, mime_type)
    upload_root = Path(settings.upload_root).expanduser().resolve()
    stored_path = persist_document(content, suffix, case_id, upload_root)
    document = CaseDocument(
        case_id=case_id,
        document_type=normalized_type,
        original_filename=Path(file.filename or "document").name[:255],
        storage_path=str(stored_path.relative_to(Path(__file__).resolve().parents[2])),
        mime_type=mime_type,
        extraction_status=extraction_status,
        extracted_data={"text": extracted_text, "note": extraction_note, "requires_human_review": True},
    )
    db.add(document)
    record_event(
        db,
        case_id,
        "DOCUMENT_UPLOADED",
        f"{normalized_type} document uploaded; extraction status: {extraction_status}. Human verification is required.",
        actor=str(current_user.id),
    )
    db.commit()
    db.refresh(document)
    return {
        "id": document.id,
        "case_id": document.case_id,
        "document_type": document.document_type,
        "original_filename": document.original_filename,
        "mime_type": document.mime_type,
        "extraction_status": document.extraction_status,
        "extracted_text": extracted_text,
        "extraction_note": extraction_note,
        "requires_human_review": True,
        "message": "Document stored. Extracted fields are not applied to the case until a human verifies them.",
    }


@router.post("/cases/{case_id}/analyze-documents")
def analyze_case_documents(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "demo", "operator", "reviewer")),
):
    case = db.get(Case, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    documents = db.query(CaseDocument).filter_by(case_id=case_id).order_by(CaseDocument.id).all()
    if not documents:
        raise HTTPException(status_code=409, detail="Upload at least one procurement document first")
    result = analyze_document_set(case, documents)
    record_event(
        db,
        case_id,
        "DOCUMENTS_ANALYZED",
        f"Structured extraction analyzed {len(documents)} documents; values were not automatically applied.",
        actor=str(current_user.id),
    )
    db.commit()
    return result


@router.get("/cases/{case_id}/documents")
def list_case_documents(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "demo", "operator", "reviewer")),
):
    if db.get(Case, case_id) is None:
        raise HTTPException(status_code=404, detail="Case not found")
    documents = db.query(CaseDocument).filter_by(case_id=case_id).order_by(CaseDocument.id).all()
    return [
        {
            "id": document.id,
            "document_type": document.document_type,
            "original_filename": document.original_filename,
            "mime_type": document.mime_type,
            "extraction_status": document.extraction_status,
            "extracted_data": document.extracted_data,
            "uploaded_at": document.uploaded_at,
        }
        for document in documents
    ]


@router.get("/cases", response_model=list[CaseOut])
def list_cases(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "demo", "operator", "reviewer")),
):
    return db.query(Case).order_by(Case.created_at.desc(), Case.id.desc()).all()


@router.get("/cases/{case_id}", response_model=CaseOut)
def get_case(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "demo", "operator", "reviewer")),
):
    case = db.get(Case, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


@router.post("/cases/{case_id}/run")
def run_case(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "demo", "operator")),
):
    case = db.get(Case, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    if case.status not in {"DOCUMENTS_RECEIVED", "DOCUMENT_REVIEW_REQUIRED"}:
        raise HTTPException(status_code=409, detail=f"Case cannot be run from status {case.status}")
    try:
        return {"case_id": case.id, **Supervisor().run(db, case, actor=str(current_user.id))}
    except AgentExecutionInProgress as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/cases/{case_id}/events")
def get_events(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "demo", "operator", "reviewer")),
):
    if db.get(Case, case_id) is None:
        raise HTTPException(status_code=404, detail="Case not found")
    events = db.query(CaseEvent).filter_by(case_id=case_id).order_by(CaseEvent.id).all()
    return [
        {
            "id": event.id,
            "event_type": event.event_type,
            "actor": event.actor,
            "details": event.details,
            "created_at": event.created_at,
        }
        for event in events
    ]


@router.get("/cases/{case_id}/messages")
def get_messages(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "demo", "operator", "reviewer")),
):
    if db.get(Case, case_id) is None:
        raise HTTPException(status_code=404, detail="Case not found")
    messages = db.query(SupplierMessage).filter_by(case_id=case_id).order_by(SupplierMessage.id).all()
    return [
        {
            "id": message.id,
            "direction": message.direction,
            "channel": message.channel,
            "body": message.body,
            "created_at": message.created_at,
        }
        for message in messages
    ]


@router.get("/cases/{case_id}/agent-runs")
def get_agent_runs(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "demo", "operator", "reviewer")),
):
    if db.get(Case, case_id) is None:
        raise HTTPException(status_code=404, detail="Case not found")
    runs = db.query(AgentRun).filter_by(case_id=case_id).order_by(AgentRun.id).all()
    return [
        {
            "id": run.id,
            "agent_name": run.agent_name,
            "execution_status": run.execution_status,
            "input_data": run.input_data,
            "output_data": run.output_data,
            "error_message": run.error_message,
            "started_at": run.started_at,
            "completed_at": run.completed_at,
        }
        for run in runs
    ]


@router.post("/cases/{case_id}/supplier-response")
def supplier_response(
    case_id: int,
    payload: SupplierResponse,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "demo", "operator")),
):
    case = db.get(Case, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    if case.status not in {"AWAITING_SUPPLIER_CLARIFICATION", "SUPPLIER_RESPONSE_RECEIVED"}:
        raise HTTPException(status_code=409, detail="Case is not awaiting supplier clarification")

    message = SupplierMessage(
        case_id=case_id,
        direction="inbound",
        body=payload.message.strip(),
        channel="simulated",
    )
    db.add(message)
    case.status = "SUPPLIER_RESPONSE_RECEIVED"
    record_event(
        db,
        case_id,
        "SUPPLIER_RESPONSE_RECEIVED",
        "Simulated supplier response recorded as untrusted input.",
        actor=str(current_user.id),
    )
    db.commit()
    db.refresh(message)
    return {
        "case_id": case_id,
        "message_id": message.id,
        "status": case.status,
        "message": "Response recorded. No external supplier was contacted.",
    }


@router.post("/cases/{case_id}/prepare-resolution")
def prepare_resolution(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "demo", "operator")),
):
    case = db.get(Case, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")

    if case.status == "AWAITING_HUMAN_APPROVAL":
        pending = (
            db.query(Approval)
            .filter_by(case_id=case_id, status="pending")
            .order_by(Approval.id.desc())
            .first()
        )
        if pending:
            return {
                "approval_id": pending.id,
                "status": pending.status,
                "proposal": pending.proposal,
                "already_prepared": True,
            }

    if case.status not in {"AWAITING_SUPPLIER_CLARIFICATION", "SUPPLIER_RESPONSE_RECEIVED"}:
        raise HTTPException(status_code=409, detail="Case is not ready for a resolution proposal")

    reconciliation = reconcile(case.po_quantity, case.grn_quantity, case.invoice_quantity, case.unit_price, case.currency)
    if reconciliation["matched"]:
        raise HTTPException(status_code=409, detail="No discrepancy exists for a resolution proposal")

    inbound = (
        db.query(SupplierMessage)
        .filter_by(case_id=case_id, direction="inbound")
        .order_by(SupplierMessage.id.desc())
        .first()
    )
    supplier_response = inbound.body.strip() if inbound and inbound.body else None
    if not supplier_response:
        raise HTTPException(
            status_code=409,
            detail="A supplier response must be recorded before preparing a resolution proposal",
        )

    Supervisor()._recover_stale_runs(
        db,
        case_id,
        str(current_user.id),
    )
    active_run = (
        db.query(AgentRun)
        .filter_by(
            case_id=case_id,
            execution_status="running",
        )
        .first()
    )
    if active_run is not None:
        raise HTTPException(
            status_code=409,
            detail="An agent execution is already in progress",
        )

    try:
        return run_resolution_graph(
            db=db,
            case_id=case_id,
            actor=str(current_user.id),
            reconciliation=reconciliation,
            supplier_response=supplier_response,
            investigation_agent_factory=InvestigationAgent,
            resolution_agent_factory=ResolutionAgent,
        )
    except AgentExecutionInProgress as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Resolution proposal could not be prepared",
        ) from exc
