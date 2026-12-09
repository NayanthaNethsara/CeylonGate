from scripts.demo_stage9 import run_demo_stage9
from tests.system import TODAY, Gateway


async def test_demo_stage9_scenario(gateway: Gateway) -> None:
    steps = await run_demo_stage9(gateway, base_date=TODAY)
    assert len(steps) == 4
    assert [step.number for step in steps] == [1, 2, 3, 4]
