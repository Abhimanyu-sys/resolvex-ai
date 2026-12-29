from types import SimpleNamespace

from app.services.document_intelligence import analyze_document_set, extract_procurement_fields


def test_extracts_procurement_fields_from_text():
    text = """RESOLVEX AI TEST DOCUMENT
PURCHASE ORDER
PO Number: PO-TEST-1001
Supplier: Northstar Components
Quantity Ordered: 100 units
Unit Price: $10.25
Currency: USD
"""
    result = extract_procurement_fields("purchase_order", text)
    assert result["po_number"] == "PO-TEST-1001"
    assert result["supplier_name"] == "Northstar Components"
    assert result["quantity"] == 100
    assert result["unit_price"] == "10.2500"


def test_document_analysis_flags_supplier_and_po_mismatch_without_applying():
    case = SimpleNamespace(id=1, supplier_name="Northstar Components", po_number="PO-100")
    document = SimpleNamespace(
        id=5,
        document_type="purchase_order",
        original_filename="wrong.pdf",
        extraction_status="text_extracted",
        extracted_data={"text": "PO Number: PO-200\nSupplier: Different Supplier\nQuantity Ordered: 100"},
    )
    result = analyze_document_set(case, [document])
    codes = {warning["code"] for warning in result["warnings"]}
    assert "SUPPLIER_NAME_MISMATCH" in codes
    assert "PO_NUMBER_MISMATCH" in codes
    assert result["auto_applied"] is False
    assert result["candidate_case_values"]["po_quantity"] == 100


def test_intake_agent_uses_uploaded_documents_without_auto_applying_values():
    from app.agents.intake import IntakeAgent

    case = SimpleNamespace(
        id=11,
        supplier_name="Northstar Components",
        po_number="PO-TEST-1001",
    )
    documents = [
        SimpleNamespace(
            id=1,
            document_type="purchase_order",
            original_filename="po.pdf",
            extraction_status="text_extracted",
            extracted_data={"text": "PO Number: PO-TEST-1001\nSupplier: Northstar Components\nQuantity Ordered: 100 units"},
        ),
        SimpleNamespace(
            id=2,
            document_type="goods_receipt",
            original_filename="grn.pdf",
            extraction_status="text_extracted",
            extracted_data={"text": "PO Number: PO-TEST-1001\nSupplier: Northstar Components\nQuantity Received: 80 units"},
        ),
        SimpleNamespace(
            id=3,
            document_type="supplier_invoice",
            original_filename="invoice.pdf",
            extraction_status="text_extracted",
            extracted_data={"text": "PO Number: PO-TEST-1001\nSupplier: Northstar Components\nQuantity Invoiced: 100 units"},
        ),
    ]
    result = IntakeAgent().run(
        case,
        {
            "po_number": "PO-TEST-1001",
            "po_quantity": 100,
            "grn_quantity": 80,
            "invoice_quantity": 100,
            "unit_price": "10.00",
        },
        documents,
    )

    assert result["valid"] is True
    assert result["document_intelligence"]["candidate_case_values"] == {
        "po_quantity": 100,
        "grn_quantity": 80,
        "invoice_quantity": 100,
    }
    assert result["document_intelligence"]["auto_applied"] is False
    assert result["requires_human_verification"] is True


def test_intake_agent_blocks_document_identity_mismatch():
    from app.agents.intake import IntakeAgent

    case = SimpleNamespace(id=12, supplier_name="Northstar Components", po_number="PO-TEST-1001")
    document = SimpleNamespace(
        id=4,
        document_type="purchase_order",
        original_filename="wrong.pdf",
        extraction_status="text_extracted",
        extracted_data={"text": "PO Number: PO-OTHER-2002\nSupplier: Different Supplier\nQuantity Ordered: 100 units"},
    )
    result = IntakeAgent().run(
        case,
        {
            "po_number": "PO-TEST-1001",
            "po_quantity": 100,
            "grn_quantity": 80,
            "invoice_quantity": 100,
            "unit_price": "10.00",
        },
        [document],
    )

    assert result["valid"] is False
    assert result["requires_human_verification"] is True
    assert {warning["code"] for warning in result["document_intelligence"]["warnings"]} == {
        "SUPPLIER_NAME_MISMATCH",
        "PO_NUMBER_MISMATCH",
    }


def test_intake_uses_latest_replacement_document_for_identity_validation():
    from app.agents.intake import IntakeAgent

    case = SimpleNamespace(id=13, supplier_name="Northstar Components", po_number="PO-TEST-1001")
    old_document = SimpleNamespace(
        id=1,
        document_type="purchase_order",
        original_filename="old-wrong.pdf",
        extraction_status="text_extracted",
        extracted_data={"text": "PO Number: PO-OLD-9999\nSupplier: Old Supplier\nQuantity Ordered: 100 units"},
    )
    replacement_document = SimpleNamespace(
        id=2,
        document_type="purchase_order",
        original_filename="replacement-correct.pdf",
        extraction_status="text_extracted",
        extracted_data={"text": "PO Number: PO-TEST-1001\nSupplier: Northstar Components\nQuantity Ordered: 100 units"},
    )
    result = IntakeAgent().run(
        case,
        {"po_number": "PO-TEST-1001", "po_quantity": 100, "grn_quantity": 80, "invoice_quantity": 100, "unit_price": "10.00"},
        [old_document, replacement_document],
    )

    assert result["valid"] is True
    assert result["document_intelligence"]["documents_analyzed"] == 1
    assert result["document_intelligence"]["superseded_document_count"] == 1
    assert result["document_intelligence"]["warnings"] == []
