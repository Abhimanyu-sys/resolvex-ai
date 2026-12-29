
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0ca23d25d6a5"
down_revision: Union[str, Sequence[str], None] = "f161d3fb38ea"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())

    existing_columns = {
        column["name"]
        for column in inspector.get_columns("cases")
    }

    required_columns = {
        "supplier_id",
        "purchase_order_id",
        "goods_receipt_id",
        "supplier_invoice_id"
    }

    if required_columns.issubset(existing_columns):
        return

    with op.batch_alter_table("cases", recreate="always") as batch_op:
        batch_op.add_column(
            sa.Column("supplier_id", sa.Integer(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("purchase_order_id", sa.Integer(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("goods_receipt_id", sa.Integer(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("supplier_invoice_id", sa.Integer(), nullable=True)
        )

        batch_op.create_foreign_key(
            "fk_cases_supplier_id_suppliers",
            "suppliers",
            ["supplier_id"],
            ["id"]
        )

        batch_op.create_foreign_key(
            "fk_cases_purchase_order_id_purchase_orders",
            "purchase_orders",
            ["purchase_order_id"],
            ["id"]
        )

        batch_op.create_foreign_key(
            "fk_cases_goods_receipt_id_goods_receipts",
            "goods_receipts",
            ["goods_receipt_id"],
            ["id"]
        )

        batch_op.create_foreign_key(
            "fk_cases_supplier_invoice_id_supplier_invoices",
            "supplier_invoices",
            ["supplier_invoice_id"],
            ["id"]
        )

        batch_op.create_index(
            "ix_cases_supplier_id",
            ["supplier_id"],
            unique=False
        )

        batch_op.create_index(
            "ix_cases_purchase_order_id",
            ["purchase_order_id"],
            unique=False
        )

        batch_op.create_index(
            "ix_cases_goods_receipt_id",
            ["goods_receipt_id"],
            unique=False
        )

        batch_op.create_index(
            "ix_cases_supplier_invoice_id",
            ["supplier_invoice_id"],
            unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("cases", recreate="always") as batch_op:
        batch_op.drop_index("ix_cases_supplier_invoice_id")
        batch_op.drop_index("ix_cases_goods_receipt_id")
        batch_op.drop_index("ix_cases_purchase_order_id")
        batch_op.drop_index("ix_cases_supplier_id")

        batch_op.drop_constraint(
            "fk_cases_supplier_invoice_id_supplier_invoices",
            type_="foreignkey"
        )

        batch_op.drop_constraint(
            "fk_cases_goods_receipt_id_goods_receipts",
            type_="foreignkey"
        )

        batch_op.drop_constraint(
            "fk_cases_purchase_order_id_purchase_orders",
            type_="foreignkey"
        )

        batch_op.drop_constraint(
            "fk_cases_supplier_id_suppliers",
            type_="foreignkey"
        )

        batch_op.drop_column("supplier_invoice_id")
        batch_op.drop_column("goods_receipt_id")
        batch_op.drop_column("purchase_order_id")
        batch_op.drop_column("supplier_id")
