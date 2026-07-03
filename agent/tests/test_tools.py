"""Tests for the tool-calling layer, run against the real mock-api app (no
network - wired in-process via an ASGI transport) so these catch real
contract mismatches between the agent and the API, not just mocked behavior.
"""

import os
import sys

import httpx
import pytest

AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOCK_API_DIR = os.path.join(os.path.dirname(AGENT_DIR), "mock-api")
sys.path.insert(0, AGENT_DIR)
sys.path.insert(0, MOCK_API_DIR)

import tools  # noqa: E402
from app import app as mock_api_app  # noqa: E402


class FakeFunctionCallParams:
    """Minimal stand-in for pipecat's FunctionCallParams - just enough to
    capture what a tool passes to result_callback."""

    def __init__(self):
        self.result = None

    async def result_callback(self, result):
        self.result = result


@pytest.fixture(autouse=True)
def wire_tools_to_in_process_mock_api(monkeypatch):
    in_process_client = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=mock_api_app),
        base_url="http://mock-api.test",
    )
    monkeypatch.setattr(tools, "_client", in_process_client)
    yield


@pytest.mark.anyio
async def test_spell_out_reference():
    params = FakeFunctionCallParams()
    await tools.spell_out_reference(params, value="cw118820")
    assert params.result["value"] == "CW118820"
    assert params.result["phonetic"] == "Charlie-Whiskey-1-1-8-8-2-0"


@pytest.mark.anyio
async def test_get_shipment_status_happy_path():
    params = FakeFunctionCallParams()
    await tools.get_shipment_status(params, reference_no="CW118820")
    assert params.result["found"] is True
    assert params.result["destination_port"] == "Auckland, NZ"


@pytest.mark.anyio
async def test_get_shipment_status_not_found_does_not_raise():
    params = FakeFunctionCallParams()
    await tools.get_shipment_status(params, reference_no="CW000000")
    assert params.result["found"] is False
    assert "CW000000" in params.result["message"]


@pytest.mark.anyio
async def test_get_container_status():
    params = FakeFunctionCallParams()
    await tools.get_container_status(params, container_no="MSCU7182204")
    assert params.result["found"] is True
    assert params.result["reference_no"] == "CW118820"


@pytest.mark.anyio
async def test_customs_status_guardrail_fields_only():
    params = FakeFunctionCallParams()
    await tools.get_customs_clearance_status(params, reference_no="CW119951")
    assert params.result["found"] is True
    assert params.result["customs_status"] == "held_for_inspection"
    assert params.result["requires_broker_action"] is True
    # The tool must never surface a release/clearance decision field, even if
    # some future API version added one - this is the guardrail's last line
    # of defense on the agent side.
    assert "release" not in params.result
    assert "cleared_by" not in params.result


@pytest.mark.anyio
async def test_send_documents():
    params = FakeFunctionCallParams()
    await tools.send_documents(
        params,
        reference_no="CW118820",
        delivery_method="email",
        contact="customer@example.co.nz",
    )
    assert params.result["status"] == "queued"


@pytest.mark.anyio
async def test_create_quote_request_never_contains_a_price():
    params = FakeFunctionCallParams()
    await tools.create_quote_request(
        params,
        origin="Shanghai, CN",
        destination="Auckland, NZ",
        cargo_type="general",
        weight_kg=1200,
        contact_name="J. Smith",
        contact_phone="+64211234567",
    )
    assert params.result["status"] == "pending_human_review"
    assert "rate" not in params.result
    assert "price" not in params.result


@pytest.mark.anyio
async def test_mock_api_outage_returns_a_graceful_result_not_an_exception(monkeypatch):
    async def raise_connect_error(*args, **kwargs):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(tools._client, "get", raise_connect_error)

    params = FakeFunctionCallParams()
    await tools.get_shipment_status(params, reference_no="CW118820")

    assert params.result["available"] is False
    assert "transfer" in params.result["message"].lower()


@pytest.mark.anyio
async def test_transfer_to_human_creates_a_handoff_and_confirms():
    params = FakeFunctionCallParams()
    await tools.transfer_to_human(
        params,
        reason="billing_dispute",
        summary="Caller wants to dispute a charge on invoice INV-4471.",
    )
    assert params.result["transferred"] is True
    assert params.result["reason"] == "billing_dispute"
    assert params.result["handoff_id"].startswith("HO-")

    # The handoff must actually be visible on the "agent console" feed, not
    # just reported back to the caller.
    listing = await tools._client.get("/handoffs")
    handoff_ids = [h["handoff_id"] for h in listing.json()]
    assert params.result["handoff_id"] in handoff_ids


@pytest.fixture
def anyio_backend():
    return "asyncio"
