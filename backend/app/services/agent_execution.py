from datetime import datetime, timezone

from sqlalchemy import or_, update

from app.models.execution import AgentRun


class AgentExecutionInProgress(Exception):
    pass


def complete_agent_run(db, run_id: int, output_data: dict) -> bool:
    result = db.execute(
        update(AgentRun)
        .where(
            AgentRun.id == run_id,
            AgentRun.execution_status == "running",
        )
        .values(
            output_data=output_data,
            execution_status="completed",
            completed_at=datetime.now(timezone.utc),
            error_message=None,
        )
    )
    if result.rowcount != 1:
        db.rollback()
        return False
    db.commit()
    return True


def fail_agent_run(db, run_id: int, error_message: str) -> bool:
    result = db.execute(
        update(AgentRun)
        .where(
            AgentRun.id == run_id,
            AgentRun.execution_status == "running",
        )
        .values(
            execution_status="failed",
            error_message=error_message,
            completed_at=datetime.now(timezone.utc),
        )
    )
    if result.rowcount != 1:
        db.rollback()
        return False
    db.commit()
    return True


def recover_agent_run(db, run_id: int, cutoff, recovered_at, error_message: str) -> bool:
    result = db.execute(
        update(AgentRun)
        .where(
            AgentRun.id == run_id,
            AgentRun.execution_status == "running",
            or_(
                AgentRun.started_at <= cutoff,
                (AgentRun.started_at.is_(None) & (AgentRun.created_at <= cutoff)),
            ),
        )
        .values(
            execution_status="failed",
            error_message=error_message,
            completed_at=recovered_at,
        )
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.rollback()
        return False
    db.commit()
    return True
