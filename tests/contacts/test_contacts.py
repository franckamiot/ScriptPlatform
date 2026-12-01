import pytest
from core.runner import run_scenario, scenario_params


@pytest.mark.parametrize("case", scenario_params("contacts"))
def test_contacts(page, case, data):
    run_scenario(page, case, data)
