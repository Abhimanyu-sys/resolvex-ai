from datetime import datetime, timedelta, timezone
from math import isfinite

from sqlalchemy.exc import IntegrityError

from app.services.agent_execution import (
    AgentExecutionInProgress,
    complete_agent_run,
    fail_agent_run,
    recover_agent_run,
)

from app.agents.communication import CommunicationAgent
from app.agents.intake import IntakeAgent
from app.agents.investigation import InvestigationAgent
from app.agents.reconciliation import ReconciliationAgent
from app.core.config import settings
from app.models.case import CaseEvent, SupplierMessage
from app.models.execution import AgentRun, CaseDocument
from app.services.audit import record_event


class Supervisor:
    def __init__(self):
        self.intake = IntakeAgent()
        self.reconciliation = ReconciliationAgent()
        self.investigation = InvestigationAgent()
        self.communication = CommunicationAgent()

    def _recover_stale_runs(self, db, case_id: int, actor: str):
        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(seconds=settings.agent_run_timeout_seconds)
        running_runs = (
            db.query(AgentRun.id, AgentRun.agent_name)
            .filter_by(case_id=case_id, execution_status="running")
            .all()
        )
        recovered_count = 0

        for run_id, agent_name in running_runs:
            message = (
                "Execution exceeded the configured timeout and was "
                "marked failed during supervisor recovery."
            )
            if recover_agent_run(db, run_id, cutoff, now, message):
                record_event(
                    db,
                    case_id,
                    "AGENT_EXECUTION_RECOVERED",
                    (
                        f"{agent_name} execution {run_id} exceeded "
                        f"the {settings.agent_run_timeout_seconds}-second "
                        "timeout and was marked failed."
                    ),
                    actor=actor,
                )
                db.commit()
                recovered_count += 1

        return recovered_count

    def _record_event_once(self, db, case_id, event_type, details, actor):
        existing = (
            db.query(CaseEvent)
            .filter_by(
                case_id=case_id,
                event_type=event_type,
                details=details,
            )
            .first()
        )
        if existing is None:
            record_event(db, case_id, event_type, details, actor=actor)

    def _valid_agent_output(self, agent_name, output_data):
        if not isinstance(output_data, dict):
            return False

        if agent_name == "intake":
            missing_fields = output_data.get("missing_fields")
            return (
                isinstance(output_data.get("valid"), bool)
                and isinstance(missing_fields, list)
                and all(isinstance(item, str) and item.strip() for item in missing_fields)
            )
        if agent_name == "reconciliation":
            variance = output_data.get("quantity_variance_invoice_vs_received")
            discrepancies = output_data.get("discrepancies")
            return (
                isinstance(output_data.get("matched"), bool)
                and isinstance(discrepancies, list)
                and all(isinstance(item, str) and item.strip() for item in discrepancies)
                and isinstance(variance, (int, float))
                and not isinstance(variance, bool)
                and isfinite(variance)
            )
        if agent_name == "investigation":
            evidence = output_data.get("evidence")
            finding = output_data.get("finding")
            return (
                isinstance(finding, str)
                and bool(finding.strip())
                and isinstance(evidence, list)
                and all(isinstance(item, dict) for item in evidence)
                and isinstance(output_data.get("requires_human_review"), bool)
            )
        if agent_name == "communication":
            draft = output_data.get("draft")
            return (
                isinstance(draft, str)
                and bool(draft.strip())
                and output_data.get("sent") is False
            )
        return True

    def _find_reusable_output(self, db, case_id, agent_name, input_data):
        completed_runs = (
            db.query(AgentRun)
            .filter_by(
                case_id=case_id,
                agent_name=agent_name,
                execution_status="completed",
            )
            .order_by(AgentRun.id.desc())
            .all()
        )
        for run in completed_runs:
            if run.input_data == input_data and self._valid_agent_output(
                agent_name,
                run.output_data,
            ):
                return run.output_data
        return None

    def _execute_agent(
        self,
        db,
        case_id: int,
        agent_name: str,
        input_data: dict,
        operation,
        actor: str = "system",
    ):
        reusable_output = self._find_reusable_output(
            db,
            case_id,
            agent_name,
            input_data,
        )
        if reusable_output is not None:
            return reusable_output, True

        started_at = datetime.now(timezone.utc)
        agent_run = AgentRun(
            case_id=case_id,
            agent_name=agent_name,
            execution_status="running",
            input_data=input_data,
            output_data=None,
            error_message=None,
            started_at=started_at,
            completed_at=None,
        )
        db.add(agent_run)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise AgentExecutionInProgress(
                f"An agent execution is already in progress for case {case_id}"
            ) from exc
        db.refresh(agent_run)
        run_id = agent_run.id

        try:
            output_data = operation()
            if not self._valid_agent_output(agent_name, output_data):
                raise ValueError(f"{agent_name} agent returned an invalid output")

            if not complete_agent_run(db, run_id, output_data):
                raise AgentExecutionInProgress(
                    f"Agent execution {run_id} lost its execution lease and cannot commit results"
                )
            return output_data, False

        except Exception as exc:
            failed = fail_agent_run(db, run_id, str(exc))
            if failed:
                record_event(
                    db,
                    case_id,
                    "AGENT_EXECUTION_FAILED",
                    f"{agent_name} agent failed: {str(exc)}",
                    actor=actor,
                )
                db.commit()
            raise

    def run(self, db, case, actor: str = "system"):
        recovered_count = self._recover_stale_runs(
            db,
            case.id,
            actor,
        )

        active_run = (
            db.query(AgentRun)
            .filter_by(
                case_id=case.id,
                execution_status="running",
            )
            .first()
        )
        if active_run is not None:
            return {
                "status": case.status,
                "message": "An agent execution is already in progress.",
                "already_running": True,
                "recovered_executions": recovered_count,
            }

        if case.status in {
            "MATCHED_READY_FOR_REVIEW",
            "AWAITING_HUMAN_APPROVAL",
        }:
            return {
                "status": case.status,
                "message": "This case has already completed supervisor processing.",
                "already_processed": True,
                "recovered_executions": recovered_count,
            }

        existing_supplier_draft = (
            db.query(SupplierMessage)
            .filter_by(
                case_id=case.id,
                direction="outbound",
                channel="simulated_draft",
            )
            .first()
        )
        if existing_supplier_draft is not None:
            return {
                "status": case.status,
                "message": "A supplier clarification draft already exists.",
                "supplier_query_drafted": True,
                "already_processed": True,
                "recovered_executions": recovered_count,
            }

        document_ids = [
            row[0]
            for row in db.query(CaseDocument.id)
            .filter(CaseDocument.case_id == case.id)
            .order_by(CaseDocument.id)
            .all()
        ]
        intake_input = {
            "po_number": case.po_number,
            "po_quantity": case.po_quantity,
            "grn_quantity": case.grn_quantity,
            "invoice_quantity": case.invoice_quantity,
            "unit_price": str(case.unit_price),
            "currency": case.currency,
            "document_ids": document_ids,
        }

        from app.agents.langgraph_workflow import run_supervisor_graph

        return run_supervisor_graph(
            supervisor=self,
            db=db,
            case_id=case.id,
            actor=actor,
            intake_input=intake_input,
            recovered_count=recovered_count,
        )
