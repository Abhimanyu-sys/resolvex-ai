import pytest

from app.evaluation.scenarios import SCENARIOS, run_scenario


@pytest.mark.parametrize("scenario", SCENARIOS, ids=[s.key for s in SCENARIOS])
def test_evaluation_scenario_passes(scenario):
    result = run_scenario(scenario)
    assert result["passed"], result["failures"]
