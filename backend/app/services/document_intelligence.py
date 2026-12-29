import re
from decimal import Decimal, InvalidOperation


FIELD_PATTERNS = {
    "po_number": [r"(?:purchase\s*order|po)\s*(?:number|no\.?|#)\s*[:#-]?\s*([A-Z0-9][A-Z0-9-]{2,})"],
    "invoice_number": [r"invoice\s*(?:number|no\.?|#)\s*[:#-]?\s*([A-Z0-9][A-Z0-9-]{2,})"],
    "grn_number": [r"(?:grn|goods\s*receipt)\s*(?:number|no\.?|#)\s*[:#-]?\s*([A-Z0-9][A-Z0-9-]{2,})"],
    "supplier_name": [r"supplier\s*[:#-]?\s*([^\r\n]{2,100})"],
    "quantity": [r"(?:quantity\s*(?:ordered|received|invoiced)?|units\s*(?:ordered|received|invoiced)?)\s*[:#-]?\s*(\d{1,9})"],
    "unit_price": [r"unit\s*price\s*[:#-]?\s*\$?\s*(\d+(?:\.\d{1,4})?)"],
    "currency": [r"currency\s*[:#-]?\s*([A-Z]{3})"],
}


def _first(patterns, text):
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return None


def extract_procurement_fields(document_type: str, text: str) -> dict:
    clean = (text or "")[:100_000]
    result = {
        "document_type": document_type,
        "po_number": _first(FIELD_PATTERNS["po_number"], clean),
        "supplier_name": _first(FIELD_PATTERNS["supplier_name"], clean),
        "currency": _first(FIELD_PATTERNS["currency"], clean),
        "quantity": _first(FIELD_PATTERNS["quantity"], clean),
        "unit_price": _first(FIELD_PATTERNS["unit_price"], clean),
        "invoice_number": _first(FIELD_PATTERNS["invoice_number"], clean),
        "grn_number": _first(FIELD_PATTERNS["grn_number"], clean),
    }
    if result["quantity"] is not None:
        result["quantity"] = int(result["quantity"])
    if result["unit_price"] is not None:
        try:
            result["unit_price"] = str(Decimal(result["unit_price"]).quantize(Decimal("0.0001")))
        except InvalidOperation:
            result["unit_price"] = None
    return {key: value for key, value in result.items() if value is not None}


def analyze_document_set(case, documents: list) -> dict:
    extracted = []
    warnings = []
    for document in documents:
        payload = document.extracted_data or {}
        text = payload.get("text", "") if isinstance(payload, dict) else ""
        fields = extract_procurement_fields(document.document_type, text)
        item = {
            "document_id": document.id,
            "document_type": document.document_type,
            "filename": document.original_filename,
            "extraction_status": document.extraction_status,
            "fields": fields,
        }
        extracted.append(item)
        supplier = fields.get("supplier_name")
        if supplier and supplier.casefold() not in case.supplier_name.casefold() and case.supplier_name.casefold() not in supplier.casefold():
            warnings.append({"document_id": document.id, "code": "SUPPLIER_NAME_MISMATCH", "message": f"Document supplier '{supplier}' does not match case supplier '{case.supplier_name}'."})
        po_number = fields.get("po_number")
        if po_number and po_number.casefold() != case.po_number.casefold():
            warnings.append({"document_id": document.id, "code": "PO_NUMBER_MISMATCH", "message": f"Document PO '{po_number}' does not match case PO '{case.po_number}'."})
    quantities = {item["document_type"]: item["fields"].get("quantity") for item in extracted if item["fields"].get("quantity") is not None}
    if len(set(quantities.values())) > 1:
        warnings.append({"code": "QUANTITY_VARIANCE", "message": "Uploaded documents contain different quantities; verify each source before applying values."})
    return {
        "case_id": case.id,
        "documents_analyzed": len(extracted),
        "extracted_documents": extracted,
        "warnings": warnings,
        "candidate_case_values": {
            "po_quantity": quantities.get("purchase_order"),
            "grn_quantity": quantities.get("goods_receipt"),
            "invoice_quantity": quantities.get("supplier_invoice"),
        },
        "auto_applied": False,
        "requires_human_verification": True,
    }
