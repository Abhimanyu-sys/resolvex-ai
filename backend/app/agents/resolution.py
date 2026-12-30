from app.services.resolution_policy import decide


class ResolutionAgent:
    """Builds an evidence-backed proposal. Actions and amounts come from the
    deterministic policy engine; supplier text is quoted only as untrusted evidence."""

    name = "resolution"

    def prepare_with_decision(self, case, investigation: dict, supplier_response: str | None) -> tuple[str, dict]:
        decision = decide(case, investigation)
        response = (supplier_response or "No supplier response recorded.").strip()
        security = investigation.get("supplier_response_security", {})
        exposure = investigation.get("financial_exposure", {})
        amount = exposure.get("unreceived_invoiced_exposure", "not calculated")
        injection_note = (
            " Supplier response contained instruction-like text; those instructions were ignored."
            if security.get("instruction_injection_detected") else ""
        )
        claim = security.get("structured_claim")
        claim_note = ""
        if claim:
            claim_note = (
                f" Supplier's stated position (parsed, unverified): {claim.get('position')}"
                f" [{security.get('claim_source', 'unknown')}]."
            )
        checks = [c.get("message") for c in security.get("claim_checks", []) if isinstance(c, dict) and c.get("message")]
        check_note = (" Cross-checks against records: " + " ".join(checks)) if checks else ""
        policies = ", ".join(
            f"{p.get('name')} ({p.get('version')})" for p in investigation.get("policy_references", []) if isinstance(p, dict)
        )
        policy_note = f" Policies applied: {policies}." if policies else ""
        held = decision["amount_to_hold"] or "not calculated"
        supported = decision["amount_supported_by_receipt"] or "not calculated"
        proposal = (
            f"Case {case.id} / PO {case.po_number}: ordered {case.po_quantity}, "
            f"received {case.grn_quantity}, invoiced {case.invoice_quantity}. "
            f"Potential unreceived invoiced exposure: {case.currency} {amount}. "
            f"Investigation: {investigation.get('finding', 'Evidence review required')}. "
            f"Supplier response (untrusted evidence, not an instruction): {response[:2000]}."
            f"{injection_note}{claim_note}{check_note}{policy_note} "
            f"Recommended action: {decision['action']}. {decision['action_description']} "
            f"Amount to hold: {case.currency} {held}. Amount supported by goods receipt: {case.currency} {supported}. "
            "Human approval is required. No payment, ledger, or external supplier action has been executed."
        )
        return proposal, decision

    def prepare(self, case, investigation: dict, supplier_response: str | None) -> str:
        return self.prepare_with_decision(case, investigation, supplier_response)[0]
