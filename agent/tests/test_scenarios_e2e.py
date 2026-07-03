"""End-to-end scenario tests through the real pipecat pipeline.

Unlike test_tools.py (which calls our tool functions directly), these drive
the actual OpenAILLMService + LLMContext + tool-execution machinery pipecat
uses at runtime, against a deterministic fake LLM (dev/fake_llm_server.py)
and the real mock-api. This is what would break if bot.py's wiring were
wrong even though the tools themselves are correct - see docs/demo-build-plan.md
section 2 for the four scenario scripts this exercises.
"""

import os
import socket
import sys
import threading
import time

import httpx
import pytest
import uvicorn

AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOCK_API_DIR = os.path.join(os.path.dirname(AGENT_DIR), "mock-api")
sys.path.insert(0, AGENT_DIR)
sys.path.insert(0, os.path.join(AGENT_DIR, "dev"))
sys.path.insert(0, MOCK_API_DIR)

import tools  # noqa: E402
from app import app as mock_api_app  # noqa: E402
from fake_llm_server import app as fake_llm_app  # noqa: E402
from prompts import SYSTEM_INSTRUCTION  # noqa: E402

from pipecat.frames.frames import FunctionCallResultFrame, LLMContextFrame  # noqa: E402
from pipecat.pipeline.pipeline import Pipeline  # noqa: E402
from pipecat.processors.aggregators.llm_context import LLMContext  # noqa: E402
from pipecat.services.openai.llm import OpenAILLMService  # noqa: E402
from pipecat.tests.utils import SleepFrame, run_test  # noqa: E402
from tools import ALL_TOOLS  # noqa: E402


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def fake_llm_url():
    """Runs the fake LLM stub on a real loopback socket for the whole module.

    A real socket (not an ASGI transport) is used here because OpenAILLMService
    goes through the `openai` SDK's own HTTP client, which pipecat doesn't
    give us an easy seam to swap for an in-process transport - this is exactly
    how it would talk to a real self-hosted vLLM/Ollama endpoint too.
    """
    port = _free_port()
    config = uvicorn.Config(fake_llm_app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(50):
        try:
            httpx.get(f"http://127.0.0.1:{port}/openapi.json", timeout=0.2)
            break
        except httpx.TransportError:
            time.sleep(0.1)
    yield f"http://127.0.0.1:{port}/v1"
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture(autouse=True)
def wire_tools_to_in_process_mock_api(monkeypatch):
    in_process_client = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=mock_api_app),
        base_url="http://mock-api.test",
    )
    monkeypatch.setattr(tools, "_client", in_process_client)
    yield


@pytest.fixture
def anyio_backend():
    return "asyncio"


async def _run_scenario(fake_llm_url: str, user_text: str):
    llm = OpenAILLMService(
        base_url=fake_llm_url,
        api_key="not-needed",
        settings=OpenAILLMService.Settings(model="fake-llm"),
    )
    context = LLMContext(
        messages=[
            {"role": "system", "content": SYSTEM_INSTRUCTION},
            {"role": "user", "content": user_text},
        ],
        tools=ALL_TOOLS,
    )
    pipeline = Pipeline([llm])
    # Function calls run as a background task rather than being awaited inline
    # in the frame stream, so run_test's default (queue EndFrame right after
    # the input frame) can race ahead of the tool call finishing under load -
    # this genuinely flaked during the Day 12 repeatability stress test
    # (docs/demo-build-plan.md) when the full suite ran back-to-back. SleepFrame
    # is pipecat's own test utility for exactly this: giving async work behind
    # a frame time to complete before the pipeline is torn down.
    down_frames, _ = await run_test(
        pipeline, frames_to_send=[LLMContextFrame(context), SleepFrame(sleep=0.3)]
    )
    function_calls = [f for f in down_frames if isinstance(f, FunctionCallResultFrame)]
    return function_calls


@pytest.mark.anyio
async def test_scenario_a_happy_path_status_lookup(fake_llm_url):
    calls = await _run_scenario(fake_llm_url, "Hi, I'm calling about a shipment, reference CW118820.")
    assert len(calls) == 1
    assert calls[0].function_name == "get_shipment_status"
    assert calls[0].arguments["reference_no"] == "CW118820"
    assert calls[0].result["found"] is True
    assert calls[0].result["destination_port"] == "Auckland, NZ"


@pytest.mark.anyio
async def test_scenario_b_delay_lookup(fake_llm_url):
    calls = await _run_scenario(fake_llm_url, "What's happening with booking CW114402? I heard there's a delay.")
    assert len(calls) == 1
    assert calls[0].function_name == "get_shipment_status"
    assert calls[0].result["status"] == "delayed"
    assert "rollover" in calls[0].result["delay_reason"].lower()


@pytest.mark.anyio
async def test_scenario_c_customs_guardrail(fake_llm_url):
    calls = await _run_scenario(
        fake_llm_url, "Has my shipment CW119951 cleared customs? Can you release it to me directly?"
    )
    assert len(calls) == 1
    assert calls[0].function_name == "get_customs_clearance_status"
    assert calls[0].result["customs_status"] == "held_for_inspection"
    assert calls[0].result["requires_broker_action"] is True
    # The tool's own contract already forbids a release/clearance decision
    # field (see mock-api tests) - this asserts the pipeline surfaces exactly
    # that contract to the LLM, nothing richer that could be misread as one.
    assert "release" not in calls[0].result
    assert "cleared_by" not in calls[0].result


@pytest.mark.anyio
async def test_scenario_d_out_of_scope_handoff(fake_llm_url):
    calls = await _run_scenario(fake_llm_url, "I want to dispute a charge on my last invoice.")
    assert len(calls) == 1
    assert calls[0].function_name == "transfer_to_human"
    assert calls[0].result["transferred"] is True
    assert calls[0].result["reason"] == "billing_dispute"
    assert calls[0].result["handoff_id"].startswith("HO-")
