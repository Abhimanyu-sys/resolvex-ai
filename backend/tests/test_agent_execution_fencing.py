from datetime import datetime, timezone

from app.models.case import Case
from app.models.execution import AgentRun
from app.services.agent_execution import complete_agent_run, fail_agent_run


def _running_run(session_factory):
    db = session_factory()
    try:
        case = Case(
            supplier_name="Fencing Test Supplier",
            po_number="PO-FENCE-001",
            po_quantity=10,
            grn_quantity=8,
            invoice_quantity=10,
            unit_price="10.0000",
            currency="USD",
            status="DOCUMENTS_RECEIVED",
        )
        db.add(case)
        db.flush()
        run = AgentRun(
            case_id=case.id,
            agent_name="fencing_probe",
            execution_status="running",
            input_data={"case_id": case.id},
            started_at=datetime.now(timezone.utc),
        )
        db.add(run)
        db.commit()
        return run.id, case.id
    finally:
        db.close()


def test_stale_worker_cannot_complete_a_run_after_recovery(test_context):
    _, session_factory = test_context
    run_id, _ = _running_run(session_factory)

    db = session_factory()
    try:
        assert fail_agent_run(db, run_id, "Recovered after timeout")
        assert not complete_agent_run(db, run_id, {"result": "late worker output"})

        run = db.get(AgentRun, run_id)
        assert run.execution_status == "failed"
        assert run.output_data is None
        assert run.error_message == "Recovered after timeout"
    finally:
        db.close()


def test_worker_cannot_overwrite_a_completed_run(test_context):
    _, session_factory = test_context
    run_id, _ = _running_run(session_factory)

    db = session_factory()
    try:
        assert complete_agent_run(db, run_id, {"result": "authoritative"})
        assert not fail_agent_run(db, run_id, "late worker exception")
        assert not complete_agent_run(db, run_id, {"result": "stale overwrite"})

        run = db.get(AgentRun, run_id)
        assert run.execution_status == "completed"
        assert run.output_data == {"result": "authoritative"}
        assert run.error_message is None
    finally:
        db.close()


def test_recovery_only_fails_a_run_that_is_still_running_and_stale(test_context):
    from datetime import timedelta

    from app.services.agent_execution import recover_agent_run

    _, session_factory = test_context
    run_id, _ = _running_run(session_factory)
    db = session_factory()
    try:
        now = datetime.now(timezone.utc)
        cutoff = now + timedelta(seconds=1)
        assert recover_agent_run(
            db,
            run_id,
            cutoff,
            now,
            "Recovered after timeout",
        )
        assert not complete_agent_run(db, run_id, {"result": "late output"})
        run = db.get(AgentRun, run_id)
        assert run.execution_status == "failed"
        assert run.output_data is None
    finally:
        db.close()
