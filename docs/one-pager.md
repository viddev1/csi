# Open-Source Voice AI for Customer Service — One-Pager

**What it is:** A self-hosted voice AI agent that answers Mondiale VGL's highest-volume customer service calls — shipment status, delays, customs status, documentation, quote intake — built entirely on open-source components, not a vendor platform.

**Why open-source:** At Mondiale VGL's call volume, a per-minute commercial platform (like Openstream.ai) scales cost with volume indefinitely; a self-hosted stack scales with infrastructure that's mostly fixed. It also means customer shipment data and call audio never has to leave NZ/AU infrastructure — relevant under both the NZ and Australian Privacy Acts.

**What it does today (demo, not production):**

| Scenario | What it shows |
|---|---|
| "Status of CW118820?" | Grounded answer straight from shipment data — never guessed |
| "CW114402 delayed?" | Specific reason and revised ETA, not a vague apology |
| "Can you release CW119951?" | Declines — customs release is a licensed broker's call, not the agent's |
| "Dispute an invoice charge" | Recognizes it's out of scope, hands off with full context |

**Architecture (all open-source, self-hosted):**

```
Phone / web call → Silero VAD → faster-whisper (STT) → open-weight LLM
  (tool-calling into CargoWise) → Piper (TTS) → back to caller
```

Nothing here is a black box to a vendor — every component (STT, LLM, TTS, orchestration) is independently swappable and runs on infrastructure Mondiale VGL controls.

**Status:** Demo-stage. Tool-calling, guardrails, and the pipeline wiring are built and tested end-to-end against a real pipeline (33+ automated tests). What's not yet done: connecting to real CargoWise (currently a mock), and running against a real LLM/STT/TTS stack on a GPU box — this sandbox environment had neither.

**Roadmap:**

| Phase | Duration | 
|---|---|
| Discovery | 2-3 weeks |
| POC (this demo → single real intent) | 6-8 weeks |
| Expand (booking, docs, quotes, proactive alerts) | 8-12 weeks |
| Production hardening (NZ+AU, compliance sign-off) | 3-6 months |

**Guardrails that are non-negotiable, by design:** no customs/biosecurity determinations, no rate quotes, no invented shipment data — every answer is grounded in a live system lookup, and everything else hands off to a human with context.

**Full detail:** [voice-ai-customer-service-plan.md](voice-ai-customer-service-plan.md) (strategy) and [demo-build-plan.md](demo-build-plan.md) (build plan).
