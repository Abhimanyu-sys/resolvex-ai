
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    String,
    Integer,
    Numeric,
    DateTime,
    ForeignKey,
    Text,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def utcnow():
    return datetime.now(timezone.utc)


class Case(Base):
    __tablename__ = "cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    supplier_id: Mapped[int | None] = mapped_column(
        ForeignKey("suppliers.id"),
        nullable=True,
        index=True
    )

    purchase_order_id: Mapped[int | None] = mapped_column(
        ForeignKey("purchase_orders.id"),
        nullable=True,
        index=True
    )

    goods_receipt_id: Mapped[int | None] = mapped_column(
        ForeignKey("goods_receipts.id"),
        nullable=True,
        index=True
    )

    supplier_invoice_id: Mapped[int | None] = mapped_column(
        ForeignKey("supplier_invoices.id"),
        nullable=True,
        index=True
    )

    supplier_name: Mapped[str] = mapped_column(String(200), nullable=False)
    po_number: Mapped[str] = mapped_column(String(100), index=True, nullable=False)

    po_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    grn_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    invoice_quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    unit_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)

    status: Mapped[str] = mapped_column(
        String(40),
        default="DOCUMENTS_RECEIVED",
        nullable=False
    )

    discrepancy_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    supplier: Mapped["Supplier | None"] = relationship()
    purchase_order: Mapped["PurchaseOrder | None"] = relationship()
    goods_receipt: Mapped["GoodsReceipt | None"] = relationship()
    supplier_invoice: Mapped["SupplierInvoice | None"] = relationship()

    events: Mapped[list["CaseEvent"]] = relationship(
        back_populates="case",
        cascade="all, delete-orphan"
    )

    approvals: Mapped[list["Approval"]] = relationship(
        back_populates="case",
        cascade="all, delete-orphan"
    )

    messages: Mapped[list["SupplierMessage"]] = relationship(
        back_populates="case",
        cascade="all, delete-orphan"
    )

    documents: Mapped[list["CaseDocument"]] = relationship(
        back_populates="case",
        cascade="all, delete-orphan"
    )

    agent_runs: Mapped[list["AgentRun"]] = relationship(
        back_populates="case",
        cascade="all, delete-orphan"
    )


class CaseEvent(Base):
    __tablename__ = "case_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    case_id: Mapped[int] = mapped_column(
        ForeignKey("cases.id"),
        index=True,
        nullable=False
    )

    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    actor: Mapped[str] = mapped_column(String(80), default="system", nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    case: Mapped["Case"] = relationship(back_populates="events")


class Approval(Base):
    __tablename__ = "approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    case_id: Mapped[int] = mapped_column(
        ForeignKey("cases.id"),
        index=True,
        nullable=False
    )

    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    proposal: Mapped[str] = mapped_column(Text, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    case: Mapped["Case"] = relationship(back_populates="approvals")


Index(
    "uq_approvals_one_pending_per_case",
    Approval.case_id,
    unique=True,
    sqlite_where=Approval.status == "pending",
    postgresql_where=Approval.status == "pending",
)


class SupplierMessage(Base):
    __tablename__ = "supplier_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    case_id: Mapped[int] = mapped_column(
        ForeignKey("cases.id"),
        index=True,
        nullable=False
    )

    direction: Mapped[str] = mapped_column(String(20), nullable=False)
    channel: Mapped[str] = mapped_column(String(30), default="simulated", nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    case: Mapped["Case"] = relationship(back_populates="messages")
