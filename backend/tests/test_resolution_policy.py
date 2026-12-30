from decimal import Decimal
from types import SimpleNamespace

from app.services.resolution_policy import decide

CASE = SimpleNamespace(po_quantity=100, grn_quantity=80, invoice_quantity=100, unit_price=Decimal("10"), currency="USD")


def _inv(position=None, codes=(), injection=False):
    security = {"instruction_injection_detected": injection, "claim_checks": [{"code": c} for c in codes]}
    if position:
        security["structured_claim"] = {"position": position}
    return {"financial_exposure": {"unreceived_invoiced_exposure": "200.00"}, "supplier_response_security": security}


def test_amounts_come_from_trusted_records_not_the_claim():
    decision = decide(CASE, _inv("offers_corrected_invoice", ["CORRECTED_INVOICE_MATCHES_RECEIPT"]))
    assert decision["action"] == "ACCEPT_CORRECTED_INVOICE"
    assert decision["amount_to_hold"] == "200.00" and decision["amount_supported_by_receipt"] == "800.00"


def test_injection_overrides_any_favourable_claim():
    decision = decide(CASE, _inv("offers_corrected_invoice", ["CORRECTED_INVOICE_MATCHES_RECEIPT"], injection=True))
    assert decision["action"] == "ESCALATE_SECURITY_REVIEW"


def test_unsupported_corrected_invoice_does_not_unlock_approval():
    decision = decide(CASE, _inv("offers_corrected_invoice", ["CORRECTED_INVOICE_NOT_SUPPORTED"]))
    assert decision["action"] == "HOLD_AND_REQUEST_EVIDENCE"


def test_decision_never_allows_automatic_payment():
    for position in (None, "confirms_shortage", "announces_backorder", "claims_full_delivery"):
        decision = decide(CASE, _inv(position))
        assert decision["automatic_payment"] is False and decision["requires_human_approval"] is True


def test_works_without_unit_price_on_case():
    bare = SimpleNamespace(po_quantity=100, grn_quantity=80, invoice_quantity=100, currency="USD")
    decision = decide(bare, _inv())
    assert decision["amount_to_hold"] == "200.00" and decision["amount_supported_by_receipt"] is None
