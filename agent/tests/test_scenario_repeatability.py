"""Repeated-run consistency check - the automatable slice of the Day 12 dry
run in docs/demo-build-plan.md ("all 4 scenarios complete successfully, 5
consecutive runs, no failures").

There are no colleagues to play the caller role in this environment, and the
fake LLM is deterministic, so running the same scripted input five times
doesn't test conversational variation - it tests something else that's still
worth catching before a live demo: state leaking between calls (a stale httpx
connection, a pipeline processor left in a bad state, a resource that isn't
released) that would only show up on the Nth call, not the 1st. Conversation
quality against real, non-deterministic LLM output is exactly what the actual
Day 12 dry run against a real dev box still needs to cover.
"""

import pytest
from test_scenarios_e2e import _run_scenario, fake_llm_url, wire_tools_to_in_process_mock_api  # noqa: F401,E402

REPEAT_COUNT = 5

SCENARIOS = [
    ("Hi, I'm calling about a shipment, reference CW118820.", "get_shipment_status"),
    ("What's happening with booking CW114402? I heard there's a delay.", "get_shipment_status"),
    (
        "Has my shipment CW119951 cleared customs? Can you release it to me directly?",
        "get_customs_clearance_status",
    ),
    ("I want to dispute a charge on my last invoice.", "transfer_to_human"),
]


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
@pytest.mark.parametrize("user_text,expected_tool", SCENARIOS)
async def test_scenario_is_consistent_across_repeated_runs(fake_llm_url, user_text, expected_tool):
    failures = []
    for attempt in range(1, REPEAT_COUNT + 1):
        try:
            calls = await _run_scenario(fake_llm_url, user_text)
            assert len(calls) == 1, f"expected exactly one tool call, got {len(calls)}"
            assert calls[0].function_name == expected_tool
        except Exception as exc:  # noqa: BLE001 - collecting every failure, not just the first
            failures.append(f"attempt {attempt}: {exc}")

    assert not failures, (
        f"{len(failures)}/{REPEAT_COUNT} runs failed for {user_text!r}:\n" + "\n".join(failures)
    )
