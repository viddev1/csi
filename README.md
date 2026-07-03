# Voice AI Customer Service Demo — Mondiale VGL

An open-source, self-hosted voice AI agent for freight-forwarding customer service (shipment status, delays, customs status, documents, quote intake), built as a demo per [docs/demo-build-plan.md](docs/demo-build-plan.md). Background and full production architecture: [docs/voice-ai-customer-service-plan.md](docs/voice-ai-customer-service-plan.md).

## Layout

```
mock-api/           FastAPI stand-in for CargoWise - fixture shipments, no real TMS access required
agent/               Pipecat voice pipeline: VAD -> STT -> LLM (tool-calling) -> TTS
  tools.py           Tool-calling layer (shipment/container/customs lookup, docs, quotes, handoff)
  spellout.py         NATO phonetic spell-back for reference/container numbers
  domain_stt.py       Whisper subclass biased for logistics vocabulary
  domain_tts.py       Piper subclass with a tuned speaking rate
  bot.py              Pipeline wiring + entry point
  scenarios/          Pipecat eval-format scripts for the four demo scenarios
  dev/fake_llm_server.py   Deterministic OpenAI-compatible stub used by the e2e tests
infra/               docker-compose to run mock-api + agent together
docs/                Strategic plan and demo build plan
```

## What's built so far

**Week 1 — foundations**
- **`mock-api`** — FastAPI stand-in for CargoWise with fixture shipments matching the four demo scenarios (happy path, delay, customs-hold, delivered), plus a `/handoffs` feed standing in for a human agent's console.
- **`agent/tools.py`** — the tool-calling layer: shipment/container lookup, customs status (guardrailed — never returns a clearance decision), document delivery, quote intake, human handoff. A network failure returns a graceful fallback instead of crashing the call.
- **`agent/bot.py`** — the real Pipecat pipeline (VAD, STT, LLM, TTS), wired for pipecat's local WebRTC dev runner and verified against the installed pipecat-ai 1.4.0 API.

**Week 2 — conversation design and tuning**
- **`agent/spellout.py`** + a `spell_out_reference` tool — the agent confirms reference/container numbers phonetically before looking anything up, rather than guessing a phonetic alphabet on its own.
- **`mock-api` `/handoffs`** + `transfer_to_human` — out-of-scope calls create a real handoff record a human agent's console would read, not just a log line.
- **`agent/domain_stt.py`** — biases faster-whisper with a logistics vocabulary prompt (container formats, NZ/AU/Asia port names).
- **`agent/domain_tts.py`** — controls Piper's speaking rate for phone clarity.
- **`agent/dev/fake_llm_server.py`** + **`agent/tests/test_scenarios_e2e.py`** — a deterministic OpenAI-compatible stub that lets the four demo scenarios run through the *real* pipecat pipeline (real tool auto-registration, real tools.py, real mock-api) without needing GPU/API-key access. This validates the plumbing, not conversation quality — see the caveat in that file.
- **`agent/scenarios/*.yaml`** — the same four scenarios written in pipecat's own eval format, ready to run with `pipecat eval run` once a real LLM is behind `bot.py` (Week 3).
- Barge-in: comes from pipecat's default VAD-driven turn handling, already wired in `bot.py` — confirmed against pipecat's own reference examples rather than needing extra config.

## Running the mock API (works anywhere, no GPU needed)

```bash
cd mock-api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest httpx
python3 -m pytest tests/ -v          # 14 passed
uvicorn app:app --reload             # http://localhost:8000
```

## Running the agent's tests (works anywhere, no GPU needed)

```bash
cd agent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt -r ../mock-api/requirements.txt
python3 -m pytest tests/ -v          # 19 passed
```

This covers the tool-calling layer, the spell-back utility, the STT/TTS tuning subclasses, and the four scenarios end-to-end through the real pipecat pipeline (against the fake LLM stub).

## Running the full voice pipeline (needs a real dev box)

This part needs things this sandbox doesn't have: outbound internet to Hugging Face (to download the faster-whisper and Piper voice models on first run) and, for anything past a scripted demo, a GPU. On a normal dev machine or the box described in the demo build plan:

```bash
cd agent
cp .env.example .env
# Point LLM_BASE_URL at a running Ollama or vLLM server (see .env.example),
# or set LLM_API_KEY/LLM_BASE_URL to a hosted OpenAI-compatible endpoint for
# quick local iteration before self-hosting is wired up.
pip install -r requirements.txt
python3 bot.py
# open http://localhost:7860 and click Connect - pipecat serves a prebuilt
# WebRTC UI, so there's nothing else to stand up for local testing.
```

Or via Docker (also needs internet + optionally GPU passthrough, see `infra/docker-compose.yml`):

```bash
cd infra
docker compose up --build
```

Once an LLM is wired up, run the same four scenarios in pipecat's own eval harness:

```bash
python bot.py --transport eval &
pipecat eval run scenarios/*.yaml -v
```

## Demo scenarios to try once it's running

See [docs/demo-build-plan.md](docs/demo-build-plan.md) section 2 for the full scripts. Quick reference against the fixture data in `mock-api/fixtures.py`:

| Say | Reference | Expect |
|---|---|---|
| "What's the status of CW118820?" | CW118820 | In transit, Shanghai → Auckland, ETA 14 July |
| "Is booking CW114402 delayed?" | CW114402 | Delayed — vessel rollover, new ETA 22 July |
| "Has CW119951 cleared customs, can you release it?" | CW119951 | Held for inspection — agent declines to authorize release, offers a broker |
| "I want to dispute an invoice charge" | — | Out of scope — warm handoff, visible on `GET /handoffs` |

## What's next (per the demo build plan)

- Week 3: latency pass against a real LLM/STT/TTS stack, internal dry runs, fallback recording, delivery rehearsal

The production path (real CargoWise integration, NZ/AU hosting, compliance sign-off) is unchanged from [docs/voice-ai-customer-service-plan.md](docs/voice-ai-customer-service-plan.md) — this demo is a subset of that architecture, not a different one.
