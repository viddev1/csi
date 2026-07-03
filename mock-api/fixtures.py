"""Fixture data standing in for CargoWise for the demo.

Reference numbers here match the scenarios in docs/demo-build-plan.md exactly,
so the voice agent demo and this API stay in sync.
"""

SHIPMENTS = {
    "CW118820": {
        "reference_no": "CW118820",
        "status": "in_transit",
        "mode": "sea",
        "container_no": "MSCU7182204",
        "container_type": "40HC",
        "origin_port": "Shanghai, CN",
        "destination_port": "Auckland, NZ",
        "vessel": "MSC Anna",
        "eta": "2026-07-14",
        "customs_status": "not_yet_arrived",
        "customer_name": "Fern Ridge Importers",
    },
    "CW114402": {
        "reference_no": "CW114402",
        "status": "delayed",
        "mode": "sea",
        "container_no": "TCLU5590142",
        "container_type": "20GP",
        "origin_port": "Ningbo, CN",
        "destination_port": "Tauranga, NZ",
        "vessel": "Ever Given II",
        "eta": "2026-07-22",
        "original_eta": "2026-07-17",
        "delay_reason": "Vessel rollover in Singapore transshipment",
        "customs_status": "not_yet_arrived",
        "customer_name": "Southern Cross Hardware",
    },
    "CW119951": {
        "reference_no": "CW119951",
        "status": "arrived_port",
        "mode": "sea",
        "container_no": "OOLU4471190",
        "container_type": "40GP",
        "origin_port": "Busan, KR",
        "destination_port": "Auckland, NZ",
        "vessel": "OOCL Auckland",
        "eta": "2026-06-29",
        "customs_status": "held_for_inspection",
        "customs_note": "Selected for physical inspection by NZ Customs. A licensed broker must confirm release.",
        "customer_name": "Northland Produce Co",
    },
    "CW102277": {
        "reference_no": "CW102277",
        "status": "delivered",
        "mode": "air",
        "container_no": None,
        "container_type": None,
        "origin_port": "Hong Kong, HK",
        "destination_port": "Wellington, NZ",
        "vessel": None,
        "eta": "2026-06-20",
        "delivered_date": "2026-06-20",
        "customs_status": "cleared",
        "customer_name": "Capital Electronics Ltd",
    },
}

# Secondary index so lookups can also be done by container number.
CONTAINER_TO_REFERENCE = {
    v["container_no"]: k for k, v in SHIPMENTS.items() if v.get("container_no")
}

# Populated at runtime by create_quote_request; kept in-memory for the demo.
QUOTE_REQUESTS: list[dict] = []

# Populated at runtime by transfer_to_human; stands in for the ACD/CRM queue
# a real human agent would see. See docs/demo-build-plan.md Day 8.
HANDOFFS: list[dict] = []
