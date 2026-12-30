from app.core.config import settings
from app.models.case import Case


def test_demo_login_is_disabled_by_default(test_context):
    client, _ = test_context
    assert client.post("/api/demo/login").status_code == 404


def test_demo_login_gives_working_reviewer_operator_access_but_not_admin(test_context, monkeypatch):
    monkeypatch.setattr(settings, "demo_mode", True)
    client, _ = test_context
    token = client.post("/api/demo/login").json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/auth/me", headers=headers).json()["role"] == "demo"
    cases = client.get("/api/cases", headers=headers).json()
    assert len(cases) == 1 and cases[0]["po_number"] == "PO-DEMO-001"
    assert client.get("/api/approvals", headers=headers).status_code == 200
    assert client.get("/api/users", headers=headers).status_code == 403
    second = client.post("/api/demo/login").json()["access_token"]
    assert len(client.get("/api/cases", headers={"Authorization": f"Bearer {second}"}).json()) == 1


def test_demo_user_can_complete_the_whole_workflow_and_trace_records_the_decision(test_context, monkeypatch):
    monkeypatch.setattr(settings, "demo_mode", True)
    client, _ = test_context
    headers = {"Authorization": f"Bearer {client.post('/api/demo/login').json()['access_token']}"}
    case_id = client.get("/api/cases", headers=headers).json()[0]["id"]

    assert client.post(f"/api/cases/{case_id}/run", headers=headers).status_code == 200
    reply = "The remaining 200 units are on backorder and will ship next week."
    assert client.post(f"/api/cases/{case_id}/supplier-response", headers=headers, json={"message": reply}).status_code == 200
    proposal = client.post(f"/api/cases/{case_id}/prepare-resolution", headers=headers).json()
    assert "AWAIT_BACKORDER_DELIVERY" in proposal["proposal"]
    assert "No payment, ledger, or external supplier action has been executed." in proposal["proposal"]

    runs = client.get(f"/api/cases/{case_id}/agent-runs", headers=headers).json()
    resolution = [r for r in runs if r["agent_name"] == "resolution"][0]["output_data"]
    assert resolution["decision"]["action"] == "AWAIT_BACKORDER_DELIVERY"
    assert resolution["decision"]["automatic_payment"] is False
    analysis = resolution["supplier_response_analysis"]
    assert analysis["claim_source"] == "deterministic_fallback"
    assert analysis["structured_claim"]["position"] == "announces_backorder"
    assert resolution["decision"]["claim_source"] == "deterministic_fallback"

    decided = client.post(f"/api/approvals/{proposal['approval_id']}/decision", headers=headers,
                          json={"decision": "approved", "comment": "ok"})
    assert decided.status_code == 200


def test_demo_login_seeds_demo_case_when_other_cases_already_exist(test_context, monkeypatch):
    monkeypatch.setattr(settings, "demo_mode", True)
    client, session_factory = test_context
    db = session_factory()
    try:
        db.add(Case(
            supplier_name="Existing Synthetic Supplier",
            po_number="PO-EXISTING-001",
            po_quantity=20,
            grn_quantity=18,
            invoice_quantity=20,
            unit_price=5,
            currency="USD",
            status="DOCUMENTS_RECEIVED",
        ))
        db.commit()
    finally:
        db.close()

    token = client.post("/api/demo/login").json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    cases = client.get("/api/cases", headers=headers).json()
    assert {case["po_number"] for case in cases} == {"PO-EXISTING-001", "PO-DEMO-001"}
