
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f161d3fb38ea"
down_revision: Union[str, Sequence[str], None] = "8f49be3d50e2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    changes = {
        "cases": {
            "unit_price": sa.Numeric(18, 4)
        },
        "purchase_order_items": {
            "unit_price": sa.Numeric(18, 4)
        },
        "purchase_orders": {
            "total_amount": sa.Numeric(18, 2)
        },
        "supplier_invoice_items": {
            "unit_price": sa.Numeric(18, 4)
        },
        "supplier_invoices": {
            "total_amount": sa.Numeric(18, 2)
        }
    }

    for table_name, columns in changes.items():
        existing = {
            column["name"]: column["type"]
            for column in inspector.get_columns(table_name)
        }

        pending = {
            name: target_type
            for name, target_type in columns.items()
            if isinstance(existing[name], sa.Float)
        }

        if pending:
            with op.batch_alter_table(
                table_name,
                recreate="always"
            ) as batch_op:
                for column_name, target_type in pending.items():
                    batch_op.alter_column(
                        column_name,
                        existing_type=existing[column_name],
                        type_=target_type,
                        existing_nullable=False
                    )


def downgrade() -> None:
    changes = {
        "supplier_invoices": {
            "total_amount": sa.Float()
        },
        "supplier_invoice_items": {
            "unit_price": sa.Float()
        },
        "purchase_orders": {
            "total_amount": sa.Float()
        },
        "purchase_order_items": {
            "unit_price": sa.Float()
        },
        "cases": {
            "unit_price": sa.Float()
        }
    }

    for table_name, columns in changes.items():
        with op.batch_alter_table(
            table_name,
            recreate="always"
        ) as batch_op:
            for column_name, target_type in columns.items():
                batch_op.alter_column(
                    column_name,
                    existing_type=sa.Numeric(),
                    type_=target_type,
                    existing_nullable=False
                )
