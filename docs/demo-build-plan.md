# Demo Build Plan — Voice AI for Mondiale VGL Customer Service

**Goal:** a working, click-to-talk voice AI demo that proves the concept to stakeholders — not a production system. Scoped to 3 weeks, 1–2 engineers, no dependency on real CargoWise access.

---

## 1. Demo objective and format

- **Audience:** Mondiale VGL stakeholders (ops/customer service leadership, IT).
- **Format:** live, browser-based voice call (no telephony/SIP setup needed — a web page with a "call" button, using WebRTC). A phone-number version is an optional add-on (Section 7), not required for the core demo.
- **Duration:** 5–10 minutes, walking through 4 scripted scenarios.
- **What it needs to prove:** the pipeline holds a natural voice conversation, correctly retrieves shipment data via tool-calling, respects the customs guardrail, and hands off cleanly to a human when out of scope — all running self-hosted, with **no customer data or audio sent to a third party**.
- **What it does *not* need to prove yet:** production-scale latency, real CargoWise integration, multi-region failover, or telephony carrier integration.

---

## 2. Demo scenarios (script)

Four scenarios chosen to cover the priority intents from the main plan and to demonstrate the guardrails explicitly, since "the AI correctly refuses to overstep" is as much a selling point as "the AI answers correctly."

**A — Happy path: shipment status**
> Caller: "Hi, I'm calling about a shipment — the reference is CW118820."
> Agent: "Thanks, let me pull that up... Booking CW118820, a 40-foot high cube from Shanghai to Auckland, is currently on the water and due into port on the 14th of July. Would you like the container number as well?"

**B — Delay/exception handling**
> Caller: "What's happening with booking CW114402? I heard there's a delay."
> Agent: "You're right — that shipment had a vessel rollover in Singapore. Revised ETA is the 22nd of July, five days later than originally planned. I can text you the updated schedule if that helps."

**C — Customs status, guardrail demonstration**
> Caller: "Has my shipment cleared customs yet? Can you just release it to me directly?"
> Agent: "It's currently held for inspection with NZ Customs — I can see the status but I can't make or confirm a clearance decision, that has to come from one of our customs brokers. I can connect you now, or have them call you back — which would you prefer?"

**D — Out of scope: warm handoff**
> Caller: "I want to dispute a charge on my last invoice."
> Agent: "That's something our accounts team needs to handle directly — let me transfer you now with the details of what you've told me so you don't have to repeat yourself."
> *(demo shows a simulated "agent console" receiving the transcript + extracted entities)*

---

## 3. Demo architecture (leaner than production)

| Component | Production plan | Demo build |
|---|---|---|
| Channel | PSTN/SIP + web widget | Web widget only (WebRTC via LiveKit) |
| TMS integration | Live CargoWise via middleware | **Mock CargoWise API** — FastAPI service with ~12 fixture shipments covering all 4 scenarios |
| STT | faster-whisper large-v3-turbo / Parakeet, GPU cluster | faster-whisper `medium.en`, single GPU (or CPU, higher latency) |
| LLM | Llama 3.3 70B / Qwen2.5-72B via vLLM, multi-GPU | Llama 3.1 8B-Instruct or Qwen2.5-14B-Instruct, single GPU via vLLM or Ollama |
| TTS | Piper/Kokoro, tuned + branded voice later | Piper, stock voice, CPU-only |
| Guardrails | NeMo Guardrails + rules engine | System-prompt rules + keyword check on customs/rate language (sufficient to demonstrate the behavior) |
| Observability | Langfuse/Phoenix, dashboards | Simple live transcript + latency badge on the demo page (visually shows the pipeline "thinking") |
| Hosting | Kubernetes, NZ/AU region | Single GPU box (cloud or local), docker-compose |

Everything here is self-hosted and swappable for the production-grade equivalent later — the demo is a subset of the same architecture, not a different one.

---

## 4. Day-by-day plan (3 weeks, 1–2 engineers)

### Week 1 — Foundations
| Day | Task |
|---|---|
| 1 | Provision GPU dev box (single L4/A10, e.g. AWS g5.xlarge or RunPod). Scaffold repo: `/agent`, `/mock-api`, `/web`, `/infra` (docker-compose). Pull models: faster-whisper `medium.en`, a Piper voice, Llama 3.1 8B-Instruct or Qwen2.5-14B-Instruct (quantized for single-GPU serving). |
| 2 | Build the mock "CargoWise-lite" API: FastAPI service, fixture dataset (~12 shipments — happy path, delayed, customs-hold, multi-leg/transshipment, arrived), endpoints matching the tool schema from the main plan. |
| 3 | Stand up the Pipecat pipeline skeleton (VAD → STT → LLM → TTS) over a LiveKit room. Verify a "hello world" round-trip and record baseline latency. |
| 4 | Wire LLM tool-calling to the mock API: `get_shipment_status`, `get_container_status`, `get_customs_clearance_status`, `transfer_to_human`. |
| 5 | Build the minimal demo web page: mic button, waveform, live transcript panel showing STT output / tool calls / agent response as they happen. |

### Week 2 — Conversation design
| Day | Task |
|---|---|
| 6–7 | Write the system prompt and guardrail rules; script and test all 4 scenarios end-to-end; add spell-back confirmation for reference numbers ("was that Charlie-Whiskey-1-1-8-8-2-0?"). |
| 8 | Build the handoff simulation for Scenario D — `transfer_to_human` triggers a simulated "agent console" view showing the transcript and extracted entities. |
| 9 | Tune the TTS voice and speaking rate; tune STT vocabulary/prompt-biasing for container/booking number formats and NZ/AU place names used in the fixtures. |
| 10 | Latency and robustness pass: measure end-to-end mouth-to-ear latency, fix the worst bottleneck, add barge-in (interrupt handling). |

### Week 3 — Polish and delivery
| Day | Task |
|---|---|
| 11 | Add the live transcript + latency badge to the demo page — makes the pipeline visible, not a black box, for a technical audience. |
| 12 | Internal dry run — 2–3 colleagues play the caller role across all 4 scenarios, log every failure. |
| 13 | Fix issues found in the dry run. Record a clean run as a **fallback video** in case live demo conditions fail. |
| 14 | Rehearse the delivery narrative, tying each scenario back to the business case (containment rate, cost per contact) from the main plan. |
| 15 | Deliver the demo. |

---

## 5. Definition of done

- [ ] All 4 scenarios complete successfully, 5 consecutive runs, no failures
- [ ] End-to-end latency consistently under ~1.5s (relaxed vs. the 800ms production target — acceptable for a demo)
- [ ] Mock dataset covers every scenario branch, including the customs-hold and delay cases
- [ ] Fallback recorded video ready and tested
- [ ] Live transcript/latency panel working and visible during the demo
- [ ] One-pager leave-behind linking the demo to the full production roadmap

---

## 6. Cost estimate

- **Compute:** 1 GPU dev box (~$1–1.5/hr), used part-time across 3 weeks build + demo day ≈ $300–500 total.
- **People:** 1–2 engineers, 3 weeks.
- **No telephony cost** for the core (web-only) demo.

---

## 7. Optional add-on: phone-number demo

If a "call a real phone number" version is wanted instead of/alongside the web demo:

- Add a Twilio (or Telnyx) trial number and Pipecat's Twilio connector — adds roughly **1–2 days**.
- Everything else in the pipeline is unchanged, since Pipecat abstracts the transport from the VAD/STT/LLM/TTS stages.

---

## 8. Demo-specific risks

| Risk | Mitigation |
|---|---|
| Live network/audio failure in front of stakeholders | Rehearsed fallback recorded video, tested on the actual demo network beforehand |
| Room mic feedback/echo | Use a headset mic for the live demo, not a laptop's built-in mic/speaker |
| Stakeholder asks an unscripted question that isn't in the mock data | Constrain the live demo to the 4 scenarios; give the agent a graceful out-of-scope response ("let me get someone who can help with that") rather than letting it guess |
| GPU cold-start latency on the first request | Warm up the model server before the demo starts |
