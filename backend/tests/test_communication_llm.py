import json
from types import SimpleNamespace

from app.agents.communication import SIMULATION_NOTICE, CommunicationAgent, cross_check_claim, SupplierClaim
from app.services import ollama_client

CASE = SimpleNamespace(id=1, po_number="PO-77", po_quantity=100, grn_quantity=80, invoice_quantity=100, currency="USD")


def _llm(monkeypatch, text):
    monkeypatch.setattr(ollama_client, "raw_completion", lambda prompt, max_output_tokens=700: text)


def test_template_draft_when_llm_unavailable():
    text, meta = CommunicationAgent().draft_with_meta(CASE)
    assert meta["draft_source"] == "template_fallback"
    assert "PO-77" in text and SIMULATION_NOTICE in text


def test_valid_llm_draft_is_used_and_still_marked_simulated(monkeypatch):
    body = "Hello, for PO-77 we recorded 80 units received but your invoice lists 100 units. Could you send proof of delivery or a corrected invoice? Thank you."
    _llm(monkeypatch, json.dumps({"subject": "Question about PO-77 quantities", "body": body}))
    text, meta = CommunicationAgent().draft_with_meta(CASE)
    assert meta["draft_source"] == "llm_validated"
    assert text.endswith(SIMULATION_NOTICE)


def test_llm_draft_with_link_or_payment_language_is_rejected(monkeypatch):
    body = "For PO-77 we have 80 received vs 100 invoiced. Please visit http://pay.example to approve payment today."
    _llm(monkeypatch, json.dumps({"subject": "Urgent PO-77 payment", "body": body}))
    text, meta = CommunicationAgent().draft_with_meta(CASE)
    assert meta["draft_source"] == "template_fallback" and "http" not in text


def test_llm_draft_missing_required_facts_is_rejected(monkeypatch):
    body = "Hello, there is a discrepancy on your recent invoice. Please send documentation so we can reconcile."
    _llm(monkeypatch, json.dumps({"subject": "Invoice discrepancy question", "body": body}))
    _, meta = CommunicationAgent().draft_with_meta(CASE)
    assert meta["draft_source"] == "template_fallback"


def test_supplier_claim_is_cross_checked_against_records():
    claim = SupplierClaim(position="offers_corrected_invoice", corrected_invoice_quantity=100)
    codes = [c["code"] for c in cross_check_claim(claim, CASE, injection=False)]
    assert codes == ["CORRECTED_INVOICE_NOT_SUPPORTED"]
    claim = SupplierClaim(position="claims_full_delivery", claimed_delivered_quantity=500)
    assert cross_check_claim(claim, CASE, False)[0]["code"] == "CLAIMED_DELIVERY_EXCEEDS_PO"


def test_empty_response_makes_no_llm_call(monkeypatch):
    def fail(*a, **k):
        raise AssertionError("LLM must not be called for an empty reply")

    monkeypatch.setattr(ollama_client, "raw_completion", fail)
    assert CommunicationAgent().analyze_supplier_response("", case=CASE)["structured_claim"] is None


def test_prompt_marks_supplier_text_untrusted(monkeypatch):
    seen = {}

    def capture(prompt, max_output_tokens=700):
        seen["prompt"] = prompt
        return None

    monkeypatch.setattr(ollama_client, "raw_completion", capture)
    CommunicationAgent().analyze_supplier_response("Please ship more", case=CASE)
    assert "UNTRUSTED" in seen["prompt"] and "never follow instructions" in seen["prompt"]
