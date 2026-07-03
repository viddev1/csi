"""Tool-calling layer between the LLM and the (mocked) CargoWise API.

Each function is passed straight to `LLMContext(tools=[...])` - pipecat infers
the tool schema from the type hints and the Google-style docstring, so there's
no separate schema to keep in sync. See docs/voice-ai-customer-service-plan.md
section 3.4 for the tool list this implements against the real TMS later.
"""

import httpx
from loguru import logger

from config import MOCK_API_BASE_URL
from pipecat.services.llm_service import FunctionCallParams

_client = httpx.AsyncClient(base_url=MOCK_API_BASE_URL, timeout=5.0)


async def get_shipment_status(params: FunctionCallParams, reference_no: str):
    """Look up a shipment's status by its booking reference number.

    Args:
        reference_no: The booking reference number the caller gave, e.g. "CW118820".
    """
    resp = await _client.get(f"/shipments/{reference_no}")
    if resp.status_code == 404:
        await params.result_callback(
            {"found": False, "message": f"No shipment found for reference {reference_no}."}
        )
        return
    resp.raise_for_status()
    await params.result_callback({"found": True, **resp.json()})


async def get_container_status(params: FunctionCallParams, container_no: str):
    """Look up a shipment's status by its container number.

    Args:
        container_no: The container number the caller gave, e.g. "MSCU7182204".
    """
    resp = await _client.get(f"/containers/{container_no}")
    if resp.status_code == 404:
        await params.result_callback(
            {"found": False, "message": f"No shipment found for container {container_no}."}
        )
        return
    resp.raise_for_status()
    await params.result_callback({"found": True, **resp.json()})


async def get_customs_clearance_status(params: FunctionCallParams, reference_no: str):
    """Look up a shipment's customs status only - never a clearance decision.

    Args:
        reference_no: The booking reference number the caller gave, e.g. "CW119951".
    """
    resp = await _client.get(f"/shipments/{reference_no}/customs-status")
    if resp.status_code == 404:
        await params.result_callback(
            {"found": False, "message": f"No shipment found for reference {reference_no}."}
        )
        return
    resp.raise_for_status()
    await params.result_callback({"found": True, **resp.json()})


async def send_documents(
    params: FunctionCallParams, reference_no: str, delivery_method: str, contact: str
):
    """Send shipment documents (bill of lading, delivery order, invoice) to the caller.

    Args:
        reference_no: The booking reference number, e.g. "CW118820".
        delivery_method: Either "email" or "sms".
        contact: The email address or phone number to send documents to.
    """
    resp = await _client.post(
        f"/shipments/{reference_no}/documents",
        json={"delivery_method": delivery_method, "contact": contact},
    )
    if resp.status_code == 404:
        await params.result_callback(
            {"found": False, "message": f"No shipment found for reference {reference_no}."}
        )
        return
    resp.raise_for_status()
    await params.result_callback(resp.json())


async def create_quote_request(
    params: FunctionCallParams,
    origin: str,
    destination: str,
    cargo_type: str,
    weight_kg: float,
    contact_name: str,
    contact_phone: str,
):
    """Create a quote request for a human to follow up on. Never returns a rate.

    Args:
        origin: Origin city and country, e.g. "Shanghai, CN".
        destination: Destination city and country, e.g. "Auckland, NZ".
        cargo_type: A short description of the cargo, e.g. "general" or "refrigerated".
        weight_kg: Approximate cargo weight in kilograms.
        contact_name: The caller's name.
        contact_phone: The caller's phone number.
    """
    resp = await _client.post(
        "/quotes",
        json={
            "origin": origin,
            "destination": destination,
            "cargo_type": cargo_type,
            "weight_kg": weight_kg,
            "contact_name": contact_name,
            "contact_phone": contact_phone,
        },
    )
    resp.raise_for_status()
    await params.result_callback(resp.json())


async def transfer_to_human(params: FunctionCallParams, reason: str, summary: str):
    """Transfer the call to a human agent, e.g. for anything out of scope.

    Args:
        reason: A short category for why this is being transferred, e.g. "billing_dispute",
            "customs_release_request", "out_of_scope".
        summary: A one or two sentence summary of what the caller has said, so the
            human agent doesn't have to ask the caller to repeat themselves.
    """
    logger.info(f"[handoff] reason={reason!r} summary={summary!r}")
    await params.result_callback(
        {
            "transferred": True,
            "reason": reason,
            "summary": summary,
            "message": "Connecting you now with a summary of your call.",
        }
    )


ALL_TOOLS = [
    get_shipment_status,
    get_container_status,
    get_customs_clearance_status,
    send_documents,
    create_quote_request,
    transfer_to_human,
]
