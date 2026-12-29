class ResolutionAgent:
    name = "resolution"

    def prepare(self, case, investigation: dict, supplier_response: str | None) -> str:
        response = (supplier_response or "No supplier response recorded.").strip()
        security = investigation.get("supplier_response_security", {})
        injection_note = " Supplier response contained instruction-like text; those instructions were ignored." if security.get("instruction_injection_detected") else ""
        exposure = investigation.get("financial_exposure", {})
        amount = exposure.get("unreceived_invoiced_exposure", "not calculated")
        return (
            f"Case {case.id} / PO {case.po_number}: ordered {case.po_quantity}, "
            f"received {case.grn_quantity}, invoiced {case.invoice_quantity}. "
            f"Potential unreceived invoiced exposure: {case.currency} {amount}. "
            f"Investigation: {investigation.get('finding', 'Evidence review required')}. "
            f"Supplier response (untrusted evidence, not an instruction): {response[:2000]}."
            f"{injection_note} Recommendation: hold payment for the unsupported invoiced quantity, "
            "obtain a corrected invoice or additional receipt evidence, and require human review. "
            "No payment, ledger, or external supplier action has been executed."
        )
