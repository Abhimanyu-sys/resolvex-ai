from decimal import Decimal, ROUND_HALF_UP


def reconcile(po_quantity: int, grn_quantity: int, invoice_quantity: int, unit_price=Decimal("0"), currency: str = "USD") -> dict:
    price = Decimal(str(unit_price or 0))
    if min(po_quantity, grn_quantity, invoice_quantity) < 0 or price < 0:
        raise ValueError("Quantities and unit price must be non-negative")
    discrepancies = []
    if po_quantity != grn_quantity:
        discrepancies.append(f"PO vs GRN quantity mismatch: ordered {po_quantity}, received {grn_quantity}.")
    if grn_quantity != invoice_quantity:
        discrepancies.append(f"GRN vs invoice quantity mismatch: received {grn_quantity}, invoiced {invoice_quantity}.")
    if po_quantity != invoice_quantity:
        discrepancies.append(f"PO vs invoice quantity mismatch: ordered {po_quantity}, invoiced {invoice_quantity}.")
    variance = invoice_quantity - grn_quantity
    exposure = (Decimal(max(variance, 0)) * price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    ordered_value = (Decimal(po_quantity) * price).quantize(Decimal("0.01"))
    received_value = (Decimal(grn_quantity) * price).quantize(Decimal("0.01"))
    invoiced_value = (Decimal(invoice_quantity) * price).quantize(Decimal("0.01"))
    return {
        "matched": len(discrepancies) == 0,
        "discrepancies": discrepancies,
        "quantity_variance_invoice_vs_received": variance,
        "quantity_variance_po_vs_received": po_quantity - grn_quantity,
        "currency": currency,
        "unit_price": str(price),
        "ordered_value": str(ordered_value),
        "received_value": str(received_value),
        "invoiced_value": str(invoiced_value),
        "unreceived_invoiced_exposure": str(exposure),
        "financial_hold_recommended": variance > 0,
    }
