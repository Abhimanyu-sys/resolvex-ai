from app.services.reconciliation import reconcile

def test_matching_quantities():
    result = reconcile(100, 100, 100)
    assert result["matched"] is True
    assert result["discrepancies"] == []

def test_invoice_exceeds_received():
    result = reconcile(1000, 800, 1000)
    assert result["matched"] is False
    assert result["quantity_variance_invoice_vs_received"] == 200
    assert any("GRN vs invoice" in item for item in result["discrepancies"])

def test_received_exceeds_ordered():
    result = reconcile(100, 120, 120)
    assert result["matched"] is False


def test_financial_exposure_is_calculated_with_decimal_precision():
    result = reconcile(100, 80, 100, "10.25", "USD")
    assert result["unreceived_invoiced_exposure"] == "205.00"
    assert result["invoiced_value"] == "1025.00"
    assert result["received_value"] == "820.00"
    assert result["financial_hold_recommended"] is True


def test_no_overbilling_has_zero_unreceived_exposure():
    result = reconcile(100, 100, 100, "9.99", "USD")
    assert result["unreceived_invoiced_exposure"] == "0.00"
    assert result["financial_hold_recommended"] is False


def test_negative_quantities_are_rejected():
    import pytest
    with pytest.raises(ValueError):
        reconcile(100, -1, 100, "10")
