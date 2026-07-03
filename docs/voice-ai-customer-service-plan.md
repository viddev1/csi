# Open-Source Voice AI Agent for Customer Service — Mondiale VGL

**Prepared for:** Mondiale VGL (Oceania freight forwarding, NZ/AU)
**Scope:** Self-hosted, open-source voice AI stack for customer service, comparable in capability to commercial platforms like Openstream.ai
**Date:** July 2026

---

## 0. Framing corrections

- **Openstream.ai is not open-source.** It's a proprietary enterprise conversational-AI platform (product name "Eva"). "Similar to Openstream.ai" is read here as: *match the capability level of a modern commercial voice-AI platform, but built entirely on open-source/open-weight components that Mondiale VGL owns and hosts.*
- This plan assumes Mondiale VGL runs (or is evaluating) **CargoWise** as its core TMS, since it's the dominant platform for forwarders at this scale in ANZ. If that assumption is wrong, swap the integration layer in Section 3.4 — the rest of the architecture is TMS-agnostic.
- This is **not** a regulated-financial-services build. AML/CFT and the NZ Biometric Processing Privacy Code only become relevant if voice-based caller authentication (voiceprint) is added later — flagged as an explicit non-goal for v1 in Section 5.

---

## 1. Why this is a good fit for freight forwarding

Industry data backs a voice-first approach here: roughly **60%+ of logistics contact-center calls** are "where is my shipment" (WISMO), booking status, or documentation requests — high-volume, low-complexity, and answerable directly from TMS data. That's exactly the profile voice AI handles well, and exactly what's expensive to staff with humans at Mondiale VGL's call volume (500K+ containers/year implies a large recurring status-check load).

**Primary intents to target, in priority order:**

1. Shipment/container status lookup (by booking ref, container no., or B/L number)
2. ETA and delay/exception updates
3. Customs clearance status (*read-only* — see guardrails)
4. Documentation requests (send B/L, delivery order, invoice via email/SMS)
5. Quote/booking intake (structured lead capture → human follow-up, not autonomous quoting)
6. Proactive outbound notifications (delay alerts, arrival notices) — later phase

---

## 2. Why open-source over a commercial platform

| Dimension | Commercial platform (e.g. Openstream.ai) | Open-source self-hosted stack |
|---|---|---|
| Cost model | Per-minute/seat licensing, scales with volume | Infra cost (mostly fixed + GPU), amortizes down at Mondiale's call volume |
| Data residency | Data typically leaves NZ/AU to vendor cloud | Can be kept entirely in NZ/AU region |
| CargoWise integration depth | Limited to vendor's connector catalogue | Full control — build exactly the tool-calling surface needed |
| Vendor lock-in | High | Low — components are swappable (STT/LLM/TTS are independent) |
| Time-to-first-value | Faster (weeks) | Slower initially (need to assemble + integrate), but no ongoing platform tax |
| Ongoing maintenance | Vendor-managed | Mondiale VGL owns upgrades, model updates, ops |

The trade-off is real: open-source buys control, cost-at-scale, and data sovereignty, at the price of needing an internal team to own the stack. Given Mondiale VGL's size, that trade-off favors open-source — but it's worth validating with a paid pilot from one commercial vendor in parallel if speed matters more than the above in year one.

---

## 3. Reference architecture

### 3.1 Pipeline (call flow)

```
Caller (PSTN/SIP) ─┐
                    ├─► Telephony ingress (SIP trunk → orchestration framework)
Web widget (WebRTC)─┘
                              │
                    ┌─────────▼─────────┐
                    │   Voice Activity   │  Silero VAD (open source)
                    │   Detection        │
                    └─────────┬─────────┘
                    ┌─────────▼─────────┐
                    │  Speech-to-Text    │  faster-whisper (large-v3-turbo) or
                    │                    │  NVIDIA Parakeet-TDT — self-hosted GPU
                    └─────────┬─────────┘
                    ┌─────────▼─────────┐
                    │  Orchestrator/LLM  │  Open-weight model (Llama 3.3 70B /
                    │  + tool-calling    │  Qwen2.5) via vLLM, function-calls into
                    │                    │  middleware for CargoWise data
                    └─────────┬─────────┘
                    ┌─────────▼─────────┐
                    │  Text-to-Speech    │  Piper or Kokoro-82M (low latency);
                    │                    │  Coqui XTTS-v2 later for a branded voice
                    └─────────┬─────────┘
                    ┌─────────▼─────────┐
                    │  Warm handoff to   │  SIP transfer into existing contact
                    │  human agent       │  centre queue, with transcript context
                    └────────────────────┘
```

### 3.2 Orchestration framework

Do **not** build on Vocode — active development has effectively stopped and it's technical debt from day one. Choose between:

- **Pipecat** — Python, pipeline-of-processors model, largest integration library, strong telephony connectors (Twilio, Telnyx, generic SIP). Best if voice is primarily phone-based.
- **LiveKit Agents** — WebRTC-native, best latency for browser/app-based voice (e.g. a "call us" widget embedded in Mondiale's shipment tracking portal), has a SIP bridge for phone too.

**Recommendation:** Pipecat as the core for phone-based customer service (matches the primary channel — inbound PSTN calls to the contact centre), with the option to add a LiveKit-based web widget later without re-architecting, since STT/LLM/TTS components are shared.

### 3.3 Model components

| Stage | Recommended | Why |
|---|---|---|
| VAD | Silero VAD | Fast, accurate, tiny footprint, MIT-licensed |
| STT | faster-whisper (large-v3-turbo) or NVIDIA Parakeet-TDT | Self-hostable on GPU; needs custom vocabulary/prompt-biasing for container numbers, port codes, NZ/AU place names, company names |
| LLM | Llama 3.3 70B or Qwen2.5-72B (vLLM), or a smaller 8–14B model if latency-critical | Open weights, strong function-calling support for TMS tool use |
| TTS | Piper or Kokoro-82M | Phone audio is 8kHz — ultra-high-fidelity TTS is wasted; prioritize latency. XTTS-v2 later if a cloned brand voice is wanted |
| Guardrails | NeMo Guardrails or a custom rules layer | Prevents the agent from making binding customs/biosecurity declarations or quoting rates outside approved bounds |
| Observability | Langfuse or Arize Phoenix | Per-call tracing, latency breakdown by pipeline stage, transcript sampling for QA |

### 3.4 CargoWise / TMS integration

Build a thin **middleware API** in front of CargoWise (via its eAdaptor/API layer or a read-replica) that exposes only what the voice agent needs as clean function-calling tools:

- `get_shipment_status(reference_no)`
- `get_container_status(container_no)`
- `get_customs_clearance_status(shipment_id)` — status only, never a determination
- `get_documents(shipment_id)` → triggers email/SMS delivery, doesn't read documents aloud
- `create_quote_request(...)` → creates a lead/task for a human, does not commit a rate
- `transfer_to_human(reason)`

This isolates the production TMS from direct load and from any LLM-side coupling — if the TMS changes, only the middleware changes.

### 3.5 Hosting

Self-host on a Kubernetes cluster in an NZ/AU-region cloud (AWS `ap-southeast-2`, or Catalyst Cloud for strict NZ-only residency) with GPU node pools for STT/TTS/LLM inference. Size GPU capacity to peak concurrent call volume, not average — voice inference needs a dedicated slice per active call.

---

## 4. Compliance and risk boundaries (NZ/AU logistics context)

- **Privacy Act 2020 (NZ)** and **Privacy Act 1988 (Cth)** both apply — Mondiale VGL operates in both markets. Customer PII (names, addresses, phone numbers, cargo details) must be handled per each Act's information privacy principles; add a call-recording/AI-disclosure notice at call start.
- **Cross-border data flows** — NZ Privacy Act IPP12 restricts sending personal information offshore without comparable safeguards. This is the strongest argument for self-hosting STT/LLM/TTS in-region rather than calling offshore APIs (OpenAI, ElevenLabs, Deepgram) with customer audio/transcripts.
- **Customs/biosecurity declarations** — NZ Customs Service and MPI (and Australian Border Force/DAFF on the AU side) require binding declarations to come from licensed customs brokers, not automated systems. The agent must be restricted to **reading back status** from CargoWise, never making or implying a clearance decision, and must escalate ambiguous customs questions to a human broker.
- **Voice biometrics — explicit non-goal for v1.** If caller authentication via voiceprint is considered later, NZ's Biometric Processing Privacy Code (in force since November 2025, compliance deadline **3 August 2026** for existing processing) would apply and require a documented proportionality assessment first. For v1, authenticate callers via booking reference + phone/account match instead — simpler, and avoids biometric-code scope entirely.

---

## 5. Roadmap

| Phase | Duration | Scope |
|---|---|---|
| **0 — Discovery** | 2–3 wks | Confirm TMS/API access (CargoWise sandbox), pull real call-driver data from the contact centre/IVR to validate top intents, choose hosting environment |
| **1 — POC** | 6–8 wks | Single intent: shipment/container status lookup, read-only CargoWise integration, self-hosted Pipecat + Silero + faster-whisper + small open LLM + Piper. Measure containment rate, latency, WER, CSAT |
| **2 — Expand** | 8–12 wks | Add booking status, documentation delivery, quote intake, proactive delay notifications; warm human handoff with transcript context; guardrails + observability hardening; security review |
| **3 — Production hardening** | 3–6 months | Multi-region (NZ+AU), load testing, DR/failover, STT vocabulary tuning on logistics jargon, branded TTS voice, full contact-centre/CRM integration, privacy impact assessment + cross-border transfer assessment |
| **4 — Advanced (ongoing)** | Ongoing | Proactive outbound comms, AI-assisted quote drafting tied to the pricing engine, omnichannel (phone/web/WhatsApp) status self-service, continuous model evaluation |

---

## 6. Team

- Product owner (customer service/ops lead) — owns intent priorities and success metrics
- 1–2 backend/integration engineers — CargoWise/TMS middleware, tool-calling API
- 1 ML/voice engineer — STT/LLM/TTS pipeline tuning, latency optimization
- 1 conversation designer — call flows, prompts, guardrail rules
- DevOps — Kubernetes + GPU infra
- Security/privacy reviewer (part-time) — privacy impact assessment, cross-border transfer review
- QA/call reviewer — transcript sampling, escalation review

---

## 7. Key risks

| Risk | Mitigation |
|---|---|
| STT misreads container/booking numbers, port codes, company names | Custom vocabulary + prompt biasing; spell-back confirmation loops; SMS/text fallback for reference numbers |
| LLM hallucinates ETA/customs status | Strict tool-grounding — the agent must call the TMS, never guess; refuse-and-transfer on missing data |
| Latency breaks the conversational feel | Target < 800ms mouth-to-ear; monitor per-stage pipeline latency |
| CargoWise API access/rate limits | Engage TMS admins early; middleware caching layer to shield production system |
| Cross-border data exposure | Self-host in NZ/AU region; avoid offshore STT/LLM/TTS APIs for customer audio |
| Framework churn | Pipecat/LiveKit Agents are actively maintained (unlike Vocode) — revisit choice only if that changes |
| Contact-centre staff resistance | Involve them in design; position as deflection of repetitive queries, not headcount replacement |

---

## 8. Success metrics

- Call containment/deflection rate (% resolved without human)
- First-call resolution rate
- Average handle time reduction (deflected calls)
- Cost per contact (self-hosted infra amortized vs. current per-call staffing cost)
- Customer satisfaction (post-call survey) / NPS
- STT word error rate on logistics-domain vocabulary
- Escalation rate and escalation-context completeness (does the human agent have to re-ask what the caller already said?)
