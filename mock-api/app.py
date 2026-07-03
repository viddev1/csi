"""Mock CargoWise-lite API.

Stands in for a real CargoWise integration during the demo build, so the voice
agent's tool-calling layer can be built and tested against a stable API shape
before real TMS access is available. See docs/voice-ai-customer-service-plan.md
section 3.4 for the production integration this mocks.
"""

import uuid
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from fixtures import CONTAINER_TO_REFERENCE, HANDOFFS, QUOTE_REQUESTS, SHIPMENTS

app = FastAPI(title="CargoWise-lite (mock)", version="0.1.0")


def _shipment_or_404(reference_no: str) -> dict:
    shipment = SHIPMENTS.get(reference_no.upper())
    if shipment is None:
        raise HTTPException(status_code=404, detail=f"No shipment found for reference '{reference_no}'")
    return shipment


@app.get("/shipments/{reference_no}")
def get_shipment(reference_no: str):
    """Shipment status by booking reference number."""
    shipment = _shipment_or_404(reference_no)
    return {
        "reference_no": shipment["reference_no"],
        "status": shipment["status"],
        "mode": shipment["mode"],
        "container_no": shipment["container_no"],
        "container_type": shipment["container_type"],
        "origin_port": shipment["origin_port"],
        "destination_port": shipment["destination_port"],
        "eta": shipment["eta"],
        "original_eta": shipment.get("original_eta"),
        "delay_reason": shipment.get("delay_reason"),
        "delivered_date": shipment.get("delivered_date"),
    }


@app.get("/containers/{container_no}")
def get_container(container_no: str):
    """Shipment status by container number."""
    reference_no = CONTAINER_TO_REFERENCE.get(container_no.upper())
    if reference_no is None:
        raise HTTPException(status_code=404, detail=f"No shipment found for container '{container_no}'")
    return get_shipment(reference_no)


@app.get("/shipments/{reference_no}/customs-status")
def get_customs_status(reference_no: str):
    """Customs clearance *status* only.

    Deliberately never returns a clearance decision or release authorization -
    those must come from a licensed customs broker, not this API or the agent
    calling it. See the guardrail note in docs/voice-ai-customer-service-plan.md
    section 4.
    """
    shipment = _shipment_or_404(reference_no)
    return {
        "reference_no": shipment["reference_no"],
        "customs_status": shipment["customs_status"],
        "note": shipment.get("customs_note"),
        "requires_broker_action": shipment["customs_status"] == "held_for_inspection",
    }


class DocumentRequest(BaseModel):
    delivery_method: str = Field(pattern="^(email|sms)$")
    contact: str


@app.post("/shipments/{reference_no}/documents")
def send_documents(reference_no: str, request: DocumentRequest):
    """Simulate sending shipment documents (bill of lading, delivery order, invoice)."""
    shipment = _shipment_or_404(reference_no)
    return {
        "reference_no": shipment["reference_no"],
        "delivery_method": request.delivery_method,
        "contact": request.contact,
        "status": "queued",
        "queued_at": datetime.now(timezone.utc).isoformat(),
    }


class QuoteRequest(BaseModel):
    origin: str
    destination: str
    cargo_type: str
    weight_kg: float
    contact_name: str
    contact_phone: str


@app.post("/quotes")
def create_quote_request(request: QuoteRequest):
    """Create a quote lead for human follow-up. Never returns a rate - the
    agent must not commit to pricing on Mondiale VGL's behalf."""
    quote_id = f"QR-{uuid.uuid4().hex[:8].upper()}"
    record = {
        "quote_request_id": quote_id,
        "status": "pending_human_review",
        **request.model_dump(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    QUOTE_REQUESTS.append(record)
    return {"quote_request_id": quote_id, "status": "pending_human_review"}


class HandoffRequest(BaseModel):
    reason: str
    summary: str
    caller_id: str | None = None


@app.post("/handoffs")
def create_handoff(request: HandoffRequest):
    """Record a call handoff, as if handing it to a human agent's console.

    Stands in for the real ACD/CRM handoff in production - see the warm
    handoff step in docs/voice-ai-customer-service-plan.md section 3.1.
    """
    handoff_id = f"HO-{uuid.uuid4().hex[:8].upper()}"
    record = {
        "handoff_id": handoff_id,
        "status": "pending",
        **request.model_dump(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    HANDOFFS.append(record)
    return record


@app.get("/handoffs")
def list_handoffs():
    """List handoffs waiting for a human agent - the simulated agent console feed."""
    return list(reversed(HANDOFFS))


@app.get("/health")
def health():
    return {"status": "ok"}
