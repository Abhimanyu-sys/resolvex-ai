"""One-click demo access for judges. Disabled unless DEMO_MODE=true.

The demo user has operator + reviewer capabilities on cases and approvals but
cannot use admin user-management endpoints. Demo data is synthetic and the
system never executes payments or contacts real suppliers.
"""
import secrets

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.database.session import get_db
from app.models.case import Case
from app.models.user import User
from app.schemas.user import TokenResponse
from app.services.audit import record_event

router = APIRouter(prefix="/api/demo", tags=["demo"])

DEMO_EMAIL = "demo@resolvex.app"


@router.post("/login", response_model=TokenResponse)
def demo_login(db: Session = Depends(get_db)):
    if not settings.demo_mode:
        raise HTTPException(status_code=404, detail="Demo mode is not enabled")
    user = db.query(User).filter(User.email == DEMO_EMAIL).first()
    if user is None:
        user = User(
            email=DEMO_EMAIL,
            full_name="Demo Reviewer",
            hashed_password=hash_password(secrets.token_urlsafe(32)),
            role="demo",
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    demo_case = db.query(Case).filter(Case.po_number == "PO-DEMO-001").first()
    if demo_case is None:
        case = Case(
            supplier_name="Northstar Components (Synthetic)",
            po_number="PO-DEMO-001",
            po_quantity=1000,
            grn_quantity=800,
            invoice_quantity=1000,
            unit_price=12.5,
            currency="USD",
            status="DOCUMENTS_RECEIVED",
        )
        db.add(case)
        db.flush()
        record_event(db, case.id, "CASE_CREATED", "Synthetic demo case created.", actor="demo")
        db.commit()
    return {"access_token": create_access_token(user_id=user.id, role=user.role), "token_type": "bearer"}
