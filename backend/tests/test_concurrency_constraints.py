import pytest
from sqlalchemy.exc import IntegrityError

from app.models.case import Approval, Case
from app.models.execution import AgentRun


def make_case(db):
    case = Case(
        supplier_name="Concurrency Supplier",
        po_number="PO-CONCURRENCY-001",
        po_quantity=100,
        grn_quantity=80,
        invoice_quantity=100,
        unit_price="25.0000",
        currency="USD",
        status="DOCUMENTS_RECEIVED",
    )
    db.add(case)
    db.commit()
    db.refresh(case)
    return case


def test_database_rejects_two_running_agent_runs_for_one_case(test_context):
    _, session_factory = test_context
    db = session_factory()
    try:
        case = make_case(db)
        db.add(
            AgentRun(
                case_id=case.id,
                agent_name="intake",
                execution_status="running",
                input_data={},
            )
        )
        db.commit()

        db.add(
            AgentRun(
                case_id=case.id,
                agent_name="reconciliation",
                execution_status="running",
                input_data={},
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    finally:
        db.close()


def test_database_rejects_two_pending_approvals_for_one_case(test_context):
    _, session_factory = test_context
    db = session_factory()
    try:
        case = make_case(db)
        db.add(Approval(case_id=case.id, status="pending", proposal="First proposal"))
        db.commit()

        db.add(Approval(case_id=case.id, status="pending", proposal="Second proposal"))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    finally:
        db.close()


def test_database_allows_new_run_after_previous_run_completes(test_context):
    _, session_factory = test_context
    db = session_factory()
    try:
        case = make_case(db)
        first = AgentRun(
            case_id=case.id,
            agent_name="intake",
            execution_status="running",
            input_data={},
        )
        db.add(first)
        db.commit()
        first.execution_status = "completed"
        db.commit()

        second = AgentRun(
            case_id=case.id,
            agent_name="reconciliation",
            execution_status="running",
            input_data={},
        )
        db.add(second)
        db.commit()

        assert first.execution_status == "completed"
        assert second.execution_status == "running"
    finally:
        db.close()
