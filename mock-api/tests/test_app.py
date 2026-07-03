import os
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app  # noqa: E402

client = TestClient(app)


def test_get_shipment_happy_path():
    resp = client.get("/shipments/CW118820")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "in_transit"
    assert body["destination_port"] == "Auckland, NZ"
    assert body["eta"] == "2026-07-14"


def test_get_shipment_is_case_insensitive():
    resp = client.get("/shipments/cw118820")
    assert resp.status_code == 200


def test_get_shipment_unknown_reference_404():
    resp = client.get("/shipments/CW999999")
    assert resp.status_code == 404


def test_get_container_resolves_to_shipment():
    resp = client.get("/containers/MSCU7182204")
    assert resp.status_code == 200
    assert resp.json()["reference_no"] == "CW118820"


def test_get_container_unknown_404():
    resp = client.get("/containers/NOPE0000000")
    assert resp.status_code == 404


def test_delayed_shipment_reports_delay_reason():
    resp = client.get("/shipments/CW114402")
    body = resp.json()
    assert body["status"] == "delayed"
    assert "rollover" in body["delay_reason"].lower()
    assert body["original_eta"] == "2026-07-17"


def test_customs_status_never_returns_a_clearance_decision():
    resp = client.get("/shipments/CW119951/customs-status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["customs_status"] == "held_for_inspection"
    assert body["requires_broker_action"] is True
    # Guardrail: the API surface itself must not expose fields that would let
    # the agent claim to release or clear a shipment.
    assert "release" not in body
    assert "cleared_by" not in body


def test_customs_status_cleared_shipment():
    resp = client.get("/shipments/CW102277/customs-status")
    body = resp.json()
    assert body["customs_status"] == "cleared"
    assert body["requires_broker_action"] is False


def test_send_documents():
    resp = client.post(
        "/shipments/CW118820/documents",
        json={"delivery_method": "email", "contact": "ops@example.co.nz"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "queued"
    assert body["delivery_method"] == "email"


def test_send_documents_rejects_bad_delivery_method():
    resp = client.post(
        "/shipments/CW118820/documents",
        json={"delivery_method": "carrier_pigeon", "contact": "ops@example.co.nz"},
    )
    assert resp.status_code == 422


def test_create_quote_request_never_returns_a_rate():
    resp = client.post(
        "/quotes",
        json={
            "origin": "Shanghai, CN",
            "destination": "Auckland, NZ",
            "cargo_type": "general",
            "weight_kg": 1200,
            "contact_name": "J. Smith",
            "contact_phone": "+64211234567",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "pending_human_review"
    assert "rate" not in body
    assert "price" not in body
    assert body["quote_request_id"].startswith("QR-")


def test_create_handoff_and_list():
    resp = client.post(
        "/handoffs",
        json={"reason": "billing_dispute", "summary": "Caller disputes a charge on INV-4471."},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "pending"
    assert body["handoff_id"].startswith("HO-")

    listing = client.get("/handoffs").json()
    assert listing[0]["handoff_id"] == body["handoff_id"]


def test_handoffs_list_is_most_recent_first():
    client.post("/handoffs", json={"reason": "out_of_scope", "summary": "first"})
    client.post("/handoffs", json={"reason": "out_of_scope", "summary": "second"})
    listing = client.get("/handoffs").json()
    assert listing[0]["summary"] == "second"
    assert listing[1]["summary"] == "first"


def test_health():
    assert client.get("/health").json() == {"status": "ok"}
