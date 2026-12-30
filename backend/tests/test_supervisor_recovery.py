
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from app.core.config import settings

from app.agents.supervisor import Supervisor
from app.models.case import Case, CaseEvent, SupplierMessage
from app.models.execution import AgentRun


def create_case(db):
    case = Case(
        supplier_name="Test Supplier",
        po_number="PO-RECOVERY-001",
        po_quantity=100,
        grn_quantity=100,
        invoice_quantity=100,
        unit_price=Decimal("25.0000"),
        currency="USD",
        status="DOCUMENTS_RECEIVED",
    )
    db.add(case)
    db.commit()
    db.refresh(case)
    return case


def create_agent_run(db, case_id, agent_name, started_at):
    run = AgentRun(
        case_id=case_id,
        agent_name=agent_name,
        execution_status="running",
        input_data={"test": True},
        output_data=None,
        error_message=None,
        started_at=started_at,
        completed_at=None,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def test_stale_agent_run_is_recovered(test_context):
    _, session_factory = test_context

    db = session_factory()
    try:
        case = create_case(db)
        stale_time = datetime.now(timezone.utc) - timedelta(minutes=20)

        run = create_agent_run(
            db,
            case.id,
            "intake",
            stale_time,
        )

        recovered_count = Supervisor()._recover_stale_runs(
            db,
            case.id,
            "test",
        )

        db.refresh(run)

        assert recovered_count == 1
        assert run.execution_status == "failed"
        assert run.completed_at is not None
        assert "timeout" in run.error_message.lower()

        event = (
            db.query(CaseEvent)
            .filter_by(
                case_id=case.id,
                event_type="AGENT_EXECUTION_RECOVERED",
            )
            .one()
        )

        assert "intake" in event.details
        assert event.actor == "test"
    finally:
        db.close()


def test_recent_agent_run_is_not_recovered(test_context):
    _, session_factory = test_context

    db = session_factory()
    try:
        case = create_case(db)
        recent_time = datetime.now(timezone.utc) - timedelta(minutes=2)

        run = create_agent_run(
            db,
            case.id,
            "reconciliation",
            recent_time,
        )

        recovered_count = Supervisor()._recover_stale_runs(
            db,
            case.id,
            "test",
        )

        db.refresh(run)

        assert recovered_count == 0
        assert run.execution_status == "running"
        assert run.completed_at is None

        event_count = (
            db.query(CaseEvent)
            .filter_by(
                case_id=case.id,
                event_type="AGENT_EXECUTION_RECOVERED",
            )
            .count()
        )

        assert event_count == 0
    finally:
        db.close()



def test_supervisor_resumes_after_investigation_failure(test_context, monkeypatch):
    import pytest

    from app.agents.investigation import InvestigationAgent

    _, session_factory = test_context
    db = session_factory()
    try:
        case = create_case(db)
        case.grn_quantity = 80
        db.commit()
        original_run = InvestigationAgent.run
        attempts = {"count": 0}

        def fail_once(agent, current_case, reconciliation, db=None, supplier_response=None):
            attempts["count"] += 1
            if attempts["count"] == 1:
                raise RuntimeError("Synthetic investigation failure")
            return original_run(
                agent,
                current_case,
                reconciliation,
                db=db,
                supplier_response=supplier_response,
            )

        monkeypatch.setattr(InvestigationAgent, "run", fail_once)
        supervisor = Supervisor()

        with pytest.raises(RuntimeError, match="Synthetic investigation failure"):
            supervisor.run(db, case, actor="test-operator")

        assert Path(settings.langgraph_checkpoint_path).is_file()
        db.expire_all()
        failed_runs = (
            db.query(AgentRun)
            .filter_by(case_id=case.id)
            .order_by(AgentRun.id)
            .all()
        )
        assert [run.agent_name for run in failed_runs] == [
            "intake",
            "reconciliation",
            "investigation",
        ]
        assert [run.execution_status for run in failed_runs] == [
            "completed",
            "completed",
            "failed",
        ]

        result = Supervisor().run(db, db.get(Case, case.id), actor="test-operator")
        db.expire_all()

        assert result["status"] == "AWAITING_SUPPLIER_CLARIFICATION"
        assert result["reused_agents"] == ["intake", "reconciliation"]
        assert Path(settings.langgraph_checkpoint_path).is_file()
        assert attempts["count"] == 2

        all_runs = (
            db.query(AgentRun)
            .filter_by(case_id=case.id)
            .order_by(AgentRun.id)
            .all()
        )
        agent_names = [run.agent_name for run in all_runs]
        assert agent_names == [
            "intake",
            "reconciliation",
            "investigation",
            "investigation",
            "communication",
        ]
        assert [run.execution_status for run in all_runs] == [
            "completed",
            "completed",
            "failed",
            "completed",
            "completed",
        ]

        assert (
            db.query(SupplierMessage)
            .filter_by(
                case_id=case.id,
                direction="outbound",
                channel="simulated_draft",
            )
            .count()
            == 1
        )

        event_types = [
            event.event_type
            for event in db.query(CaseEvent)
            .filter_by(case_id=case.id)
            .order_by(CaseEvent.id)
            .all()
        ]
        assert event_types.count("INTAKE_VALIDATED") == 1
        assert event_types.count("DISCREPANCY_DETECTED") == 1
        assert event_types.count("INVESTIGATION_COMPLETED") == 1
        assert event_types.count("SUPPLIER_QUERY_DRAFTED") == 1
        assert event_types.count("AGENT_EXECUTION_FAILED") == 1
    finally:
        db.close()


def test_completed_agent_output_is_not_reused_when_input_changes(test_context):
    _, session_factory = test_context
    db = session_factory()
    try:
        case = create_case(db)
        supervisor = Supervisor()
        first_input = {"value": 1}
        first_output, reused = supervisor._execute_agent(
            db,
            case.id,
            "test_agent",
            first_input,
            lambda: {"result": "first"},
        )
        assert first_output == {"result": "first"}
        assert reused is False

        second_output, reused = supervisor._execute_agent(
            db,
            case.id,
            "test_agent",
            {"value": 2},
            lambda: {"result": "second"},
        )
        assert second_output == {"result": "second"}
        assert reused is False

        third_output, reused = supervisor._execute_agent(
            db,
            case.id,
            "test_agent",
            {"value": 1},
            lambda: {"result": "should-not-run"},
        )
        assert third_output == {"result": "first"}
        assert reused is True
        assert (
            db.query(AgentRun)
            .filter_by(case_id=case.id, agent_name="test_agent")
            .count()
            == 2
        )
    finally:
        db.close()



def test_invalid_completed_agent_output_is_not_reused(test_context):
    _, session_factory = test_context
    db = session_factory()
    try:
        case = create_case(db)
        invalid_run = AgentRun(
            case_id=case.id,
            agent_name="intake",
            execution_status="completed",
            input_data={"po_number": "PO-RECOVERY-001"},
            output_data={"unexpected": "shape"},
            started_at=datetime.now(timezone.utc) - timedelta(minutes=1),
            completed_at=datetime.now(timezone.utc),
        )
        db.add(invalid_run)
        db.commit()

        output, reused = Supervisor()._execute_agent(
            db,
            case.id,
            "intake",
            {"po_number": "PO-RECOVERY-001"},
            lambda: {"valid": True, "missing_fields": []},
        )

        assert output == {"valid": True, "missing_fields": []}
        assert reused is False
        assert (
            db.query(AgentRun)
            .filter_by(case_id=case.id, agent_name="intake")
            .count()
            == 2
        )
    finally:
        db.close()


def test_communication_failure_resumes_without_repeating_prior_agents(test_context, monkeypatch):
    import pytest

    from app.agents.communication import CommunicationAgent

    _, session_factory = test_context
    db = session_factory()
    try:
        case = create_case(db)
        case.grn_quantity = 80
        db.commit()
        original_draft = CommunicationAgent.draft_supplier_query
        attempts = {"count": 0}

        def fail_once(agent, current_case):
            attempts["count"] += 1
            if attempts["count"] == 1:
                raise RuntimeError("Synthetic communication failure")
            return original_draft(agent, current_case)

        monkeypatch.setattr(CommunicationAgent, "draft_supplier_query", fail_once)
        supervisor = Supervisor()

        with pytest.raises(RuntimeError, match="Synthetic communication failure"):
            supervisor.run(db, case, actor="test-operator")

        assert Path(settings.langgraph_checkpoint_path).is_file()
        db.expire_all()
        failed_runs = (
            db.query(AgentRun)
            .filter_by(case_id=case.id)
            .order_by(AgentRun.id)
            .all()
        )
        assert [run.agent_name for run in failed_runs] == [
            "intake",
            "reconciliation",
            "investigation",
            "communication",
        ]
        assert failed_runs[-1].execution_status == "failed"

        result = Supervisor().run(db, db.get(Case, case.id), actor="test-operator")
        db.expire_all()

        assert result["status"] == "AWAITING_SUPPLIER_CLARIFICATION"
        assert result["reused_agents"] == ["intake", "reconciliation", "investigation"]
        assert attempts["count"] == 2
        assert (
            db.query(SupplierMessage)
            .filter_by(
                case_id=case.id,
                direction="outbound",
                channel="simulated_draft",
            )
            .count()
            == 1
        )
        all_runs = (
            db.query(AgentRun)
            .filter_by(case_id=case.id)
            .order_by(AgentRun.id)
            .all()
        )
        assert [run.execution_status for run in all_runs] == [
            "completed",
            "completed",
            "completed",
            "failed",
            "completed",
        ]
    finally:
        db.close()


def test_supervisor_recovers_stale_run_then_retries_stage(test_context):
    _, session_factory = test_context
    db = session_factory()
    try:
        case = create_case(db)
        stale_run = create_agent_run(
            db,
            case.id,
            "intake",
            datetime.now(timezone.utc) - timedelta(minutes=20),
        )

        result = Supervisor().run(db, case, actor="test-operator")
        db.expire_all()
        db.refresh(stale_run)

        assert result["status"] == "MATCHED_READY_FOR_REVIEW"
        assert result["recovered_executions"] == 1
        assert stale_run.execution_status == "failed"
        assert (
            db.query(AgentRun)
            .filter_by(case_id=case.id, agent_name="intake", execution_status="completed")
            .count()
            == 1
        )
        assert (
            db.query(CaseEvent)
            .filter_by(case_id=case.id, event_type="AGENT_EXECUTION_RECOVERED")
            .count()
            == 1
        )
    finally:
        db.close()


def test_agent_output_validation_rejects_non_finite_or_malformed_values():
    supervisor = Supervisor()

    assert not supervisor._valid_agent_output(
        "reconciliation",
        {
            "matched": False,
            "discrepancies": [],
            "quantity_variance_invoice_vs_received": float("nan"),
        },
    )
    assert not supervisor._valid_agent_output(
        "reconciliation",
        {
            "matched": False,
            "discrepancies": [],
            "quantity_variance_invoice_vs_received": True,
        },
    )
    assert not supervisor._valid_agent_output(
        "investigation",
        {
            "finding": "A discrepancy exists",
            "evidence": ["not-a-structured-evidence-item"],
            "requires_human_review": True,
        },
    )
    assert not supervisor._valid_agent_output(
        "communication",
        {"draft": "   ", "sent": False},
    )



def test_graph_thread_id_changes_when_workflow_inputs_change():
    from app.agents.langgraph_workflow import _thread_id

    first = _thread_id("supervisor", 10, {"po_quantity": 100, "grn_quantity": 80})
    same = _thread_id("supervisor", 10, {"grn_quantity": 80, "po_quantity": 100})
    changed = _thread_id("supervisor", 10, {"po_quantity": 100, "grn_quantity": 79})

    assert first == same
    assert first != changed


def test_checkpoint_survives_graph_reconstruction_and_resumes_failed_node(test_context):
    import pytest
    from typing import TypedDict
    from langgraph.graph import END, START, StateGraph

    from app.agents.langgraph_workflow import _invoke_checkpointed

    class CheckpointState(TypedDict, total=False):
        completed_agents: list[str]
        result: str

    first_node_calls = {"count": 0}
    second_node_calls = {"count": 0}

    def build_graph():
        def first_node(state: CheckpointState):
            first_node_calls["count"] += 1
            return {"completed_agents": ["first"]}

        def second_node(state: CheckpointState):
            second_node_calls["count"] += 1
            if second_node_calls["count"] == 1:
                raise RuntimeError("Simulated process interruption")
            return {"result": "resumed"}

        builder = StateGraph(CheckpointState)
        builder.add_node("first", first_node)
        builder.add_node("second", second_node)
        builder.add_edge(START, "first")
        builder.add_edge("first", "second")
        builder.add_edge("second", END)
        return builder

    initial_state = {"completed_agents": []}
    thread_id = "checkpoint-restart-test:case-1"

    with pytest.raises(RuntimeError, match="Simulated process interruption"):
        _invoke_checkpointed(build_graph(), initial_state, thread_id)

    result, previously_completed = _invoke_checkpointed(
        build_graph(),
        initial_state,
        thread_id,
    )

    assert previously_completed == ["first"]
    assert result["result"] == "resumed"
    assert first_node_calls["count"] == 1
    assert second_node_calls["count"] == 2


def test_postgres_checkpoint_uri_normalizes_sqlalchemy_driver(monkeypatch):
    from app.agents import langgraph_workflow
    from app.core.config import settings

    monkeypatch.setattr(settings, "database_url", "postgresql+psycopg://user:pass@db.example/test")
    assert langgraph_workflow._postgres_checkpoint_uri() == "postgresql://user:pass@db.example/test"


def test_postgres_checkpoint_uri_rejects_sqlite(monkeypatch):
    import pytest
    from app.agents import langgraph_workflow
    from app.core.config import settings

    monkeypatch.setattr(settings, "database_url", "sqlite:///./test.db")
    with pytest.raises(RuntimeError, match="requires a PostgreSQL DATABASE_URL"):
        langgraph_workflow._postgres_checkpoint_uri()
