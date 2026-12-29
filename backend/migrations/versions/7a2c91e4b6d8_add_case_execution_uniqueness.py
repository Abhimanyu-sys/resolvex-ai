from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "7a2c91e4b6d8"
down_revision: Union[str, Sequence[str], None] = "0ca23d25d6a5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    duplicate_running = bind.execute(
        sa.text(
            "SELECT case_id, COUNT(*) AS total FROM agent_runs "
            "WHERE execution_status = 'running' GROUP BY case_id HAVING COUNT(*) > 1"
        )
    ).first()
    if duplicate_running is not None:
        raise RuntimeError(
            "Cannot add execution uniqueness: a case has multiple running agent runs. "
            "Resolve those runs before upgrading."
        )

    duplicate_pending = bind.execute(
        sa.text(
            "SELECT case_id, COUNT(*) AS total FROM approvals "
            "WHERE status = 'pending' GROUP BY case_id HAVING COUNT(*) > 1"
        )
    ).first()
    if duplicate_pending is not None:
        raise RuntimeError(
            "Cannot add approval uniqueness: a case has multiple pending approvals. "
            "Resolve those approvals before upgrading."
        )

    existing_indexes = {
        table_name: {
            index["name"]
            for index in sa.inspect(bind).get_indexes(table_name)
        }
        for table_name in ("agent_runs", "approvals")
    }

    if "uq_agent_runs_one_running_per_case" not in existing_indexes["agent_runs"]:
        op.create_index(
            "uq_agent_runs_one_running_per_case",
            "agent_runs",
            ["case_id"],
            unique=True,
            sqlite_where=sa.text("execution_status = 'running'"),
            postgresql_where=sa.text("execution_status = 'running'"),
        )

    if "uq_approvals_one_pending_per_case" not in existing_indexes["approvals"]:
        op.create_index(
            "uq_approvals_one_pending_per_case",
            "approvals",
            ["case_id"],
            unique=True,
            sqlite_where=sa.text("status = 'pending'"),
            postgresql_where=sa.text("status = 'pending'"),
        )


def downgrade() -> None:
    op.drop_index("uq_approvals_one_pending_per_case", table_name="approvals")
    op.drop_index("uq_agent_runs_one_running_per_case", table_name="agent_runs")
