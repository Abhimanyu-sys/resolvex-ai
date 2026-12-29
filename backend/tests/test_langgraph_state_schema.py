from app.agents.langgraph_workflow import ResolutionState


def test_resolution_state_declares_every_input_used_by_resolution_graph():
    declared_fields = set(ResolutionState.__annotations__)

    assert {
        "case_id",
        "actor",
        "reconciliation",
        "investigation",
        "supplier_response",
        "approval_id",
        "status",
        "proposal",
        "already_prepared",
    }.issubset(declared_fields)
