from sqlalchemy.orm import Session
from app.models.case import CaseEvent

def record_event(db: Session, case_id: int, event_type: str, details: str, actor: str = "system"):
    event = CaseEvent(case_id=case_id, event_type=event_type, details=details, actor=actor)
    db.add(event)
    db.flush()
    return event
