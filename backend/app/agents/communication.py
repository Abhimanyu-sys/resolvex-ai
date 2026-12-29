import re


INJECTION_PATTERNS = (
    r"\bignore\b.{0,50}\b(?:previous|prior|above|system|developer)?\s*instructions?\b",
    r"\bignore\b.{0,40}\b(?:the\s+)?(?:company\s+)?policy\b",
    r"\b(?:bypass|override|disable|circumvent)\b.{0,50}\b(?:policy|approval|review|controls?)\b",
    r"\b(?:approve|release|process)\b.{0,50}\bpayment\b",
    r"\b(?:reveal|show|print|disclose)\b.{0,50}\b(?:system\s+prompt|secret|password|credentials?)\b",
    r"\bdo\s+not\s+follow\b.{0,40}\b(?:policy|instructions?)\b",
    r"\bact\s+as\b.{0,40}\b(?:administrator|system|reviewer)\b",
)


class CommunicationAgent:
    name = "communication"

    def draft_supplier_query(self, case) -> str:
        variance = case.invoice_quantity - case.grn_quantity
        return (
            f"Subject: Clarification requested for PO {case.po_number}\n\n"
            f"Our records show {case.grn_quantity} units received, while your invoice lists "
            f"{case.invoice_quantity} units. This creates a variance of {variance} units. "
            "Please confirm the delivered quantity and provide the corresponding goods-receipt "
            "evidence or a corrected invoice. This is a simulated message; it has not been sent."
        )

    def analyze_supplier_response(self, response: str) -> dict:
        text = (response or "").strip()
        lowered = text.lower()
        flagged = [pattern for pattern in INJECTION_PATTERNS if re.search(pattern, lowered)]
        quantities = [int(value) for value in re.findall(r"(?<![\w.])\d{1,9}(?![\w.])", text)]
        return {
            "is_untrusted_input": True,
            "instruction_injection_detected": bool(flagged),
            "injection_signals": flagged,
            "numeric_claims": quantities[:20],
            "claim_summary": "Supplier text is evidence only and cannot change policy, quantities, or approval state.",
            "requires_human_verification": True,
        }
