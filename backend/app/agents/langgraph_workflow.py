import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from contextlib import closing
from threading import Lock
from pathlib import Path

from sqlalchemy.exc import IntegrityError
from typing import TypedDict

os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")

from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from app.core.config import settings
from app.agents.communication import CommunicationAgent
from app.models.case import Approval, Case, SupplierMessage
from app.models.execution import AgentRun, CaseDocument
from app.services.audit import record_event
from app.services.agent_execution import (
    AgentExecutionInProgress,
    complete_agent_run,
    fail_agent_run,
)


class SupervisorState(TypedDict, total=False):
    case_id: int
    actor: str
    intake_input: dict
    intake_result: dict
    reconciliation: dict
    investigation: dict
    supplier_query: dict
    status: str
    reused_agents: list[str]
    completed_agents: list[str]


class ResolutionState(TypedDict, total=False):
    case_id: int
    actor: str
    reconciliation: dict
    investigation: dict
    supplier_response: str | None
    approval_id: int
    status: str
    proposal: str
    already_prepared: bool


def _checkpoint_path() -> Path:
    configured_path = Path(settings.langgraph_checkpoint_path).expanduser()
    if configured_path.is_absolute():
        return configured_path
    backend_root = Path(__file__).resolve().parents[2]
    return backend_root / configured_path


def _thread_id(prefix: str, case_id: int, payload: dict) -> str:
    serialized = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )
    fingerprint = hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:24]
    return f"{prefix}:{case_id}:{fingerprint}"


_POSTGRES_CHECKPOINT_SETUP_LOCK = Lock()
_POSTGRES_CHECKPOINT_SETUP_COMPLETE = False


def _postgres_checkpoint_uri() -> str:
    database_url = settings.database_url
    if database_url.startswith("postgresql+psycopg://"):
        return "postgresql://" + database_url[len("postgresql+psycopg://"):]
    if database_url.startswith("postgresql://"):
        return database_url
    raise RuntimeError(
        "LANGGRAPH_CHECKPOINT_BACKEND=postgres requires a PostgreSQL DATABASE_URL"
    )


def _invoke_with_checkpointer(builder, initial_state: dict, thread_id: str, checkpointer):
    graph = builder.compile(checkpointer=checkpointer)
    config = {"configurable": {"thread_id": thread_id}}
    previous_state = graph.get_state(config)
    previous_completed = []
    if previous_state and isinstance(previous_state.values, dict):
        previous_completed = list(
            previous_state.values.get("completed_agents", [])
        )

    if previous_state and previous_state.next:
        result = graph.invoke(None, config=config)
    else:
        result = graph.invoke(initial_state, config=config)
    return result, previous_completed


def _invoke_checkpointed(builder, initial_state: dict, thread_id: str):
    if settings.langgraph_checkpoint_backend == "postgres":
        import psycopg
        from psycopg.rows import dict_row
        from langgraph.checkpoint.postgres import PostgresSaver

        global _POSTGRES_CHECKPOINT_SETUP_COMPLETE
        with psycopg.connect(
            _postgres_checkpoint_uri(),
            autocommit=True,
            row_factory=dict_row,
            prepare_threshold=0,
        ) as connection:
            checkpointer = PostgresSaver(
                connection,
                serde=JsonPlusSerializer(allowed_msgpack_modules=None),
            )
            with _POSTGRES_CHECKPOINT_SETUP_LOCK:
                if not _POSTGRES_CHECKPOINT_SETUP_COMPLETE:
                    checkpointer.setup()
                    _POSTGRES_CHECKPOINT_SETUP_COMPLETE = True
            return _invoke_with_checkpointer(
                builder, initial_state, thread_id, checkpointer
            )

    path = _checkpoint_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(
        sqlite3.connect(
            str(path),
            timeout=30,
            check_same_thread=False,
        )
    ) as connection:
        connection.execute("PRAGMA busy_timeout=30000")
        checkpointer = SqliteSaver(
            connection,
            serde=JsonPlusSerializer(allowed_msgpack_modules=None),
        )
        return _invoke_with_checkpointer(
            builder, initial_state, thread_id, checkpointer
        )


def _draft_output(communication, case) -> dict:
    """Draft the supplier query; record how it was produced (LLM vs template)."""
    text = communication.draft_supplier_query(case)
    meta = getattr(communication, "last_draft_meta", None) or {}
    output = {"draft": text, "sent": False}
    if meta:
        output["draft_source"] = meta.get("draft_source")
        output["llm_meta"] = {key: meta[key] for key in ("provider", "attempts", "status", "reason") if key in meta}
    return output


def _case_or_raise(db, case_id: int) -> Case:
    case = db.get(Case, case_id)
    if case is None:
        raise ValueError(f"Case {case_id} no longer exists")
    return case


def _append_unique(values: list[str], value: str) -> list[str]:
    result = list(values)
    if value not in result:
        result.append(value)
    return result


def run_supervisor_graph(
    supervisor,
    db,
    case_id: int,
    actor: str,
    intake_input: dict,
    recovered_count: int,
) -> dict:
    def intake_node(state: SupervisorState) -> dict:
        case = _case_or_raise(db, state["case_id"])
        document_ids = state["intake_input"].get("document_ids", [])
        documents = (
            db.query(CaseDocument)
            .filter(CaseDocument.case_id == case.id, CaseDocument.id.in_(document_ids))
            .order_by(CaseDocument.id)
            .all()
            if document_ids
            else []
        )
        output, reused = supervisor._execute_agent(
            db,
            case.id,
            "intake",
            state["intake_input"],
            lambda: supervisor.intake.run(case, state["intake_input"], documents),
            state["actor"],
        )
        supervisor._record_event_once(
            db,
            case.id,
            "INTAKE_VALIDATED",
            str(output),
            state["actor"],
        )

        status = case.status
        if not output.get("valid"):
            case.status = "DOCUMENT_REVIEW_REQUIRED"
            status = case.status
            supervisor._record_event_once(
                db,
                case.id,
                "INTAKE_REQUIRES_REVIEW",
                str(output.get("missing_fields", [])),
                state["actor"],
            )
            db.commit()

        reused_agents = list(state.get("reused_agents", []))
        if reused:
            reused_agents = _append_unique(reused_agents, "intake")

        completed_agents = _append_unique(
            list(state.get("completed_agents", [])),
            "intake",
        )
        return {
            "intake_result": output,
            "status": status,
            "reused_agents": reused_agents,
            "completed_agents": completed_agents,
        }

    def route_after_intake(state: SupervisorState) -> str:
        return "continue" if state["intake_result"].get("valid") else "stop"

    def reconciliation_node(state: SupervisorState) -> dict:
        case = _case_or_raise(db, state["case_id"])
        output, reused = supervisor._execute_agent(
            db,
            case.id,
            "reconciliation",
            state["intake_input"],
            lambda: supervisor.reconciliation.run(case),
            state["actor"],
        )

        if output.get("matched"):
            case.status = "MATCHED_READY_FOR_REVIEW"
            case.discrepancy_summary = "No quantity discrepancy detected."
            supervisor._record_event_once(
                db,
                case.id,
                "RECONCILIATION_MATCHED",
                case.discrepancy_summary,
                state["actor"],
            )
        else:
            case.discrepancy_summary = " ".join(output["discrepancies"])
            supervisor._record_event_once(
                db,
                case.id,
                "DISCREPANCY_DETECTED",
                case.discrepancy_summary,
                state["actor"],
            )
        db.commit()

        reused_agents = list(state.get("reused_agents", []))
        if reused:
            reused_agents = _append_unique(reused_agents, "reconciliation")

        completed_agents = _append_unique(
            list(state.get("completed_agents", [])),
            "reconciliation",
        )
        return {
            "reconciliation": output,
            "status": case.status,
            "reused_agents": reused_agents,
            "completed_agents": completed_agents,
        }

    def route_after_reconciliation(state: SupervisorState) -> str:
        return "stop" if state["reconciliation"].get("matched") else "continue"

    def investigation_node(state: SupervisorState) -> dict:
        case = _case_or_raise(db, state["case_id"])
        reconciliation = state["reconciliation"]
        investigation_input = {
            "reconciliation": reconciliation,
            "po_quantity": case.po_quantity,
            "grn_quantity": case.grn_quantity,
            "invoice_quantity": case.invoice_quantity,
        }
        output, reused = supervisor._execute_agent(
            db,
            case.id,
            "investigation",
            investigation_input,
            lambda: supervisor.investigation.run(case, reconciliation, db=db),
            state["actor"],
        )
        supervisor._record_event_once(
            db,
            case.id,
            "INVESTIGATION_COMPLETED",
            str(output),
            state["actor"],
        )
        db.commit()

        reused_agents = list(state.get("reused_agents", []))
        if reused:
            reused_agents = _append_unique(reused_agents, "investigation")

        completed_agents = _append_unique(
            list(state.get("completed_agents", [])),
            "investigation",
        )
        return {
            "investigation": output,
            "reused_agents": reused_agents,
            "completed_agents": completed_agents,
        }

    def communication_node(state: SupervisorState) -> dict:
        case = _case_or_raise(db, state["case_id"])
        communication_input = {
            "case_id": case.id,
            "po_number": case.po_number,
            "grn_quantity": case.grn_quantity,
            "invoice_quantity": case.invoice_quantity,
        }
        output, reused = supervisor._execute_agent(
            db,
            case.id,
            "communication",
            communication_input,
            lambda: _draft_output(supervisor.communication, case),
            state["actor"],
        )

        existing_draft = (
            db.query(SupplierMessage)
            .filter_by(
                case_id=case.id,
                direction="outbound",
                channel="simulated_draft",
            )
            .first()
        )
        if existing_draft is None:
            db.add(
                SupplierMessage(
                    case_id=case.id,
                    direction="outbound",
                    channel="simulated_draft",
                    body=output["draft"],
                )
            )
            record_event(
                db,
                case.id,
                "SUPPLIER_QUERY_DRAFTED",
                "A supplier clarification draft was saved. No external message was sent.",
                actor=state["actor"],
            )

        case.status = "AWAITING_SUPPLIER_CLARIFICATION"
        db.commit()

        reused_agents = list(state.get("reused_agents", []))
        if reused:
            reused_agents = _append_unique(reused_agents, "communication")

        completed_agents = _append_unique(
            list(state.get("completed_agents", [])),
            "communication",
        )
        return {
            "supplier_query": output,
            "status": case.status,
            "reused_agents": reused_agents,
            "completed_agents": completed_agents,
            "supplier_query_drafted": True,
        }

    builder = StateGraph(SupervisorState)
    builder.add_node("intake", intake_node)
    builder.add_node("reconciliation", reconciliation_node)
    builder.add_node("investigation", investigation_node)
    builder.add_node("communication", communication_node)
    builder.add_edge(START, "intake")
    builder.add_conditional_edges(
        "intake",
        route_after_intake,
        {"continue": "reconciliation", "stop": END},
    )
    builder.add_conditional_edges(
        "reconciliation",
        route_after_reconciliation,
        {"continue": "investigation", "stop": END},
    )
    builder.add_edge("investigation", "communication")
    builder.add_edge("communication", END)

    initial_state: SupervisorState = {
        "case_id": case_id,
        "actor": actor,
        "intake_input": intake_input,
        "reused_agents": [],
        "completed_agents": [],
    }
    thread_id = _thread_id("supervisor", case_id, intake_input)
    result, previously_completed = _invoke_checkpointed(
        builder,
        initial_state,
        thread_id,
    )

    reused_agents = []
    for agent_name in previously_completed + result.get("reused_agents", []):
        reused_agents = _append_unique(reused_agents, agent_name)

    response = {
        "status": result["status"],
        "recovered_executions": recovered_count,
        "reused_agents": reused_agents,
    }
    if "intake_result" in result and result["status"] == "DOCUMENT_REVIEW_REQUIRED":
        response["intake"] = result["intake_result"]
    if "reconciliation" in result:
        response["reconciliation"] = result["reconciliation"]
    if "investigation" in result:
        response["investigation"] = result["investigation"]
    if result.get("supplier_query_drafted"):
        response["supplier_query_drafted"] = True
    return response


def _valid_investigation_output(output: object) -> bool:
    return (
        isinstance(output, dict)
        and isinstance(output.get("finding"), str)
        and bool(output["finding"].strip())
        and isinstance(output.get("evidence"), list)
        and all(isinstance(item, dict) for item in output["evidence"])
        and isinstance(output.get("requires_human_review"), bool)
    )


def run_resolution_graph(
    db,
    case_id: int,
    actor: str,
    reconciliation: dict,
    supplier_response: str | None,
    investigation_agent_factory,
    resolution_agent_factory,
) -> dict:
    def investigation_node(state: ResolutionState) -> dict:
        case = _case_or_raise(db, state["case_id"])
        base_investigation_input = {
            "reconciliation": state["reconciliation"],
            "po_quantity": case.po_quantity,
            "grn_quantity": case.grn_quantity,
            "invoice_quantity": case.invoice_quantity,
        }
        investigation_input = {
            **base_investigation_input,
            "supplier_response": state.get("supplier_response"),
        }
        completed_runs = (
            db.query(AgentRun)
            .filter_by(
                case_id=case.id,
                agent_name="investigation",
                execution_status="completed",
            )
            .order_by(AgentRun.id.desc())
            .all()
        )
        investigation = None
        supplier_response_security = CommunicationAgent().analyze_supplier_response(
            state.get("supplier_response") or "", case=case
        )
        for completed_run in completed_runs:
            stored_input = completed_run.input_data or {}
            if (
                stored_input == base_investigation_input
                and _valid_investigation_output(completed_run.output_data)
            ):
                investigation = {
                    **completed_run.output_data,
                    "supplier_response_security": supplier_response_security,
                }
                break
            if (
                stored_input == investigation_input
                and _valid_investigation_output(completed_run.output_data)
            ):
                investigation = completed_run.output_data
                break

        if investigation is None:
            run = AgentRun(
                case_id=case.id,
                agent_name="investigation",
                execution_status="running",
                input_data=investigation_input,
                output_data=None,
                started_at=datetime.now(timezone.utc),
            )
            db.add(run)
            try:
                db.commit()
            except IntegrityError as exc:
                db.rollback()
                raise AgentExecutionInProgress(
                    f"An agent execution is already in progress for case {case.id}"
                ) from exc
            db.refresh(run)
            run_id = run.id

            try:
                investigation = investigation_agent_factory().run(
                    case,
                    state["reconciliation"],
                    db=db,
                    supplier_response=state.get("supplier_response"),
                )
                if not _valid_investigation_output(investigation):
                    raise ValueError("investigation agent returned an invalid output")
                if not complete_agent_run(db, run_id, investigation):
                    raise AgentExecutionInProgress(
                        f"Investigation execution {run_id} lost its execution lease"
                    )
            except Exception as exc:
                failed = fail_agent_run(db, run_id, str(exc))
                if failed:
                    record_event(
                        db,
                        case.id,
                        "AGENT_EXECUTION_FAILED",
                        f"investigation agent failed during resolution preparation: {str(exc)}",
                        actor=state["actor"],
                    )
                    db.commit()
                raise

        return {"investigation": investigation}

    def resolution_node(state: ResolutionState) -> dict:
        case = _case_or_raise(db, state["case_id"])
        resolution_input = {
            "investigation": state["investigation"],
            "supplier_response": state.get("supplier_response"),
        }

        completed_runs = (
            db.query(AgentRun)
            .filter_by(
                case_id=case.id,
                agent_name="resolution",
                execution_status="completed",
            )
            .order_by(AgentRun.id.desc())
            .all()
        )
        proposal = None
        for completed_run in completed_runs:
            output = completed_run.output_data
            if (
                completed_run.input_data == resolution_input
                and isinstance(output, dict)
                and isinstance(output.get("proposal"), str)
                and output["proposal"].strip()
                and output.get("financial_action_executed") is False
            ):
                proposal = output["proposal"]
                break

        if proposal is None:
            run = AgentRun(
                case_id=case.id,
                agent_name="resolution",
                execution_status="running",
                input_data=resolution_input,
                output_data=None,
                started_at=datetime.now(timezone.utc),
            )
            db.add(run)
            try:
                db.commit()
            except IntegrityError as exc:
                db.rollback()
                raise AgentExecutionInProgress(
                    f"An agent execution is already in progress for case {case.id}"
                ) from exc
            db.refresh(run)
            run_id = run.id

            try:
                resolution_agent = resolution_agent_factory()
                decision = None
                if hasattr(resolution_agent, "prepare_with_decision"):
                    proposal, decision = resolution_agent.prepare_with_decision(
                        case,
                        state["investigation"],
                        state.get("supplier_response"),
                    )
                else:
                    proposal = resolution_agent.prepare(
                        case,
                        state["investigation"],
                        state.get("supplier_response"),
                    )
                if not isinstance(proposal, str) or not proposal.strip():
                    raise ValueError("resolution agent returned an invalid proposal")

                run_output = {
                    "proposal": proposal,
                    "financial_action_executed": False,
                }
                if decision is not None:
                    run_output["decision"] = decision
                    run_output["supplier_response_analysis"] = (
                        state["investigation"].get("supplier_response_security")
                    )
                if not complete_agent_run(
                    db,
                    run_id,
                    run_output,
                ):
                    raise AgentExecutionInProgress(
                        f"Resolution execution {run_id} lost its execution lease"
                    )
            except Exception as exc:
                failed = fail_agent_run(db, run_id, str(exc))
                if failed:
                    record_event(
                        db,
                        case.id,
                        "AGENT_EXECUTION_FAILED",
                        f"resolution agent failed: {str(exc)}",
                        actor=state["actor"],
                    )
                    db.commit()
                raise

        pending = (
            db.query(Approval)
            .filter_by(case_id=case.id, status="pending")
            .order_by(Approval.id.desc())
            .first()
        )
        if pending is not None:
            return {
                "approval_id": pending.id,
                "status": pending.status,
                "proposal": pending.proposal,
                "already_prepared": True,
            }

        approval = Approval(
            case_id=case.id,
            proposal=proposal,
            status="pending",
        )
        db.add(approval)
        case.resolution_summary = proposal
        case.status = "AWAITING_HUMAN_APPROVAL"
        record_event(
            db,
            case.id,
            "RESOLUTION_PREPARED",
            "Evidence-backed proposal prepared. Human approval required.",
            actor=state["actor"],
        )
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            existing_pending = (
                db.query(Approval)
                .filter_by(case_id=case.id, status="pending")
                .order_by(Approval.id.desc())
                .first()
            )
            if existing_pending is not None:
                return {
                    "approval_id": existing_pending.id,
                    "status": existing_pending.status,
                    "proposal": existing_pending.proposal,
                    "already_prepared": True,
                }
            raise AgentExecutionInProgress(
                f"Another resolution request is active for case {case.id}"
            ) from exc
        db.refresh(approval)
        return {
            "approval_id": approval.id,
            "status": approval.status,
            "proposal": proposal,
            "already_prepared": False,
        }

    builder = StateGraph(ResolutionState)
    builder.add_node("investigation", investigation_node)
    builder.add_node("resolution", resolution_node)
    builder.add_edge(START, "investigation")
    builder.add_edge("investigation", "resolution")
    builder.add_edge("resolution", END)

    initial_state: ResolutionState = {
        "case_id": case_id,
        "actor": actor,
        "reconciliation": reconciliation,
        "supplier_response": supplier_response,
    }
    case = _case_or_raise(db, case_id)
    thread_id = _thread_id("resolution", case_id, {
        "reconciliation": reconciliation,
        "supplier_response": supplier_response,
        "po_quantity": case.po_quantity,
        "grn_quantity": case.grn_quantity,
        "invoice_quantity": case.invoice_quantity,
    })
    result, _ = _invoke_checkpointed(builder, initial_state, thread_id)
    return {
        "approval_id": result["approval_id"],
        "status": result["status"],
        "proposal": result["proposal"],
        "already_prepared": result["already_prepared"],
    }
