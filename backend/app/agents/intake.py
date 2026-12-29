from decimal import Decimal, InvalidOperation

from app.services.document_intelligence import analyze_document_set


class IntakeAgent:
    name = "intake"

    def validate(self, payload: dict) -> dict:
        required = ("po_number", "po_quantity", "grn_quantity", "invoice_quantity", "unit_price")
        missing = [key for key in required if payload.get(key) is None]
        errors = []
        for key in ("po_quantity", "grn_quantity", "invoice_quantity"):
            value = payload.get(key)
            if value is not None and (not isinstance(value, int) or isinstance(value, bool) or value < 0):
                errors.append(f"{key} must be a non-negative integer")
        if payload.get("unit_price") is not None:
            try:
                if Decimal(str(payload["unit_price"])) < 0:
                    errors.append("unit_price must be non-negative")
            except (InvalidOperation, ValueError):
                errors.append("unit_price must be a valid decimal")
        return {"valid": not missing and not errors, "missing_fields": missing, "validation_errors": errors}

    def run(self, case, payload: dict, documents: list) -> dict:
        result = self.validate(payload)
        latest_by_type = {}
        for document in documents:
            latest_by_type[document.document_type] = document
        active_documents = [latest_by_type[key] for key in sorted(latest_by_type)]
        analysis = analyze_document_set(case, active_documents)
        analysis["superseded_document_count"] = max(0, len(documents) - len(active_documents))
        identity_codes = {"SUPPLIER_NAME_MISMATCH", "PO_NUMBER_MISMATCH"}
        identity_warnings = [warning for warning in analysis["warnings"] if warning.get("code") in identity_codes]
        if identity_warnings:
            result["valid"] = False
            result["validation_errors"].append(
                "Uploaded documents do not consistently identify this case; human review is required."
            )
        result["document_intelligence"] = analysis
        result["requires_human_verification"] = bool(documents) or bool(result["missing_fields"])
        return result
