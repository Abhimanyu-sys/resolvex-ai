"""Deterministic resolution policy engine.

The LLM may parse a supplier's message into a structured claim, but the action
and every amount below are produced by plain code from trusted records. The
output is a *proposal*: it always requires human approval and never executes
a payment, ledger change or external message.
"""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

ACTIONS = {
    "NO_ACTION_MATCHED": "Documents match; no exception action is required.",
    "APPROVE_SUPPORTED_INVOICE": "The invoice quantity is supported by goods received; route for normal approval and track the purchase-order shortfall.",
    "HOLD_AND_REQUEST_EVIDENCE": "Recommend: hold payment for the unsupported invoiced quantity and request proof of delivery or a corrected invoice.",
    "ACCEPT_CORRECTED_INVOICE": "Recommend: hold payment until the corrected invoice is received; its quantity matches goods received, so approve only the receipt-supported amount.",
    "AWAIT_BACKORDER_DELIVERY": "Recommend: hold payment for the unreceived quantity until the backordered units are delivered and receipted; the supplier's backorder matches the variance.",
    "REQUEST_CREDIT_NOTE": "The supplier acknowledges a shortage: hold payment for the unsupported quantity and request a credit note for it.",
    "ESCALATE_FOR_PROOF_OF_DELIVERY": "Recommend: hold payment for the unsupported invoiced quantity; the supplier's delivery claim conflicts with the goods receipt, so escalate and require proof of delivery.",
    "ESCALATE_OVER_RECEIPT": "Goods received exceed the quantity ordered; hold payment and escalate for review before accepting the surplus.",
    "ESCALATE_SECURITY_REVIEW": "Recommend: hold payment for the unsupported invoiced quantity and escalate: the supplier message contained instruction-like content that was ignored.",
}


def _money(value) -> Decimal | None:
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError, TypeError):
        return None


def decide(case, investigation: dict) -> dict:
    po, grn, inv = case.po_quantity, case.grn_quantity, case.invoice_quantity
    currency = getattr(case, "currency", "USD")
    variance = inv - grn

    exposure = _money((investigation.get("financial_exposure") or {}).get("unreceived_invoiced_exposure"))
    unit_price = getattr(case, "unit_price", None)
    price = _money(unit_price) if unit_price is not None else None
    if exposure is None and price is not None:
        exposure = (Decimal(max(variance, 0)) * Decimal(str(unit_price))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    supported = (Decimal(grn) * Decimal(str(unit_price))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if price is not None else None

    security = investigation.get("supplier_response_security") or {}
    claim = security.get("structured_claim") or None
    check_codes = [item.get("code") for item in security.get("claim_checks", []) if isinstance(item, dict)]
    position = (claim or {}).get("position")

    rationale: list[str] = []
    if security.get("instruction_injection_detected"):
        action = "ESCALATE_SECURITY_REVIEW"
        rationale.append("Instruction-like supplier text detected; supplier content cannot alter policy or approval.")
    elif grn > po:
        action = "ESCALATE_OVER_RECEIPT"
        rationale.append(f"Received {grn} exceeds ordered {po}.")
    elif variance <= 0:
        action = "NO_ACTION_MATCHED" if po == grn == inv else "APPROVE_SUPPORTED_INVOICE"
        rationale.append(f"Invoiced {inv} does not exceed received {grn}.")
    elif position == "offers_corrected_invoice" and "CORRECTED_INVOICE_MATCHES_RECEIPT" in check_codes:
        action = "ACCEPT_CORRECTED_INVOICE"
        rationale.append("Supplier offers a corrected invoice whose quantity equals goods received.")
    elif position == "announces_backorder" and "BACKORDER_MATCHES_VARIANCE" in check_codes:
        action = "AWAIT_BACKORDER_DELIVERY"
        rationale.append("Supplier's backorder quantity equals the unreceived invoiced quantity.")
    elif position == "claims_full_delivery" or any(c in check_codes for c in ("CLAIMED_DELIVERY_EXCEEDS_PO", "DELIVERY_CLAIM_CONFLICTS_WITH_GRN")):
        action = "ESCALATE_FOR_PROOF_OF_DELIVERY"
        rationale.append("Supplier's delivery claim conflicts with the goods-receipt record.")
    elif position == "confirms_shortage":
        action = "REQUEST_CREDIT_NOTE"
        rationale.append("Supplier acknowledges a shortage.")
    else:
        action = "HOLD_AND_REQUEST_EVIDENCE"
        rationale.append("No verified supplier evidence supports the invoiced quantity." if claim is None
                         else "Supplier statement does not match the records or is unclear.")
        if "CORRECTED_INVOICE_NOT_SUPPORTED" in check_codes:
            rationale.append("Offered corrected quantity does not equal goods received.")
        if "BACKORDER_QUANTITY_MISMATCH" in check_codes:
            rationale.append("Backorder quantity does not match the variance.")

    hold = exposure if variance > 0 and exposure is not None else (Decimal("0.00") if variance <= 0 else None)
    return {
        "action": action,
        "action_description": ACTIONS[action],
        "rationale": rationale,
        "currency": currency,
        "amount_to_hold": str(hold) if hold is not None else None,
        "amount_supported_by_receipt": str(supported) if supported is not None else None,
        "claim_position": position,
        "claim_source": security.get("claim_source"),
        "claim_check_codes": check_codes,
        "requires_human_approval": True,
        "automatic_payment": False,
        "engine": "rule_based_v1",
    }
