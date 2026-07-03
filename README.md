# Voice AI Customer Service Demo — Mondiale VGL

An open-source, self-hosted voice AI agent for freight-forwarding customer service (shipment status, delays, customs status, documents, quote intake), built as a demo per [docs/demo-build-plan.md](docs/demo-build-plan.md). Background and full production architecture: [docs/voice-ai-customer-service-plan.md](docs/voice-ai-customer-service-plan.md).

## Layout

```
mock-api/   FastAPI stand-in for CargoWise - fixture shipments, no real TMS access required
agent/      Pipecat voice pipeline: VAD -> STT -> LLM (tool-calling) -> TTS
infra/      docker-compose to run both together
docs/       Strategic plan and demo build plan
```

## What's built so far

- **`mock-api`** — fully working FastAPI service with fixture shipments matching the four demo scenarios (happy path, delay, customs-hold, delivered). 12 tests, all passing.
- **`agent/tools.py`** — the tool-calling layer the LLM uses to talk to CargoWise (mocked for now): shipment/container lookup, customs status (guardrailed — never returns a clearance decision), document delivery, quote intake, human handoff. Tested end-to-end against the mock API in-process (no network).
- **`agent/prompts.py`** — the system prompt encoding the guardrails from the main plan (never guess shipment data, never claim to clear/release a shipment, never quote a rate, hand off what's out of scope).
- **`agent/bot.py`** — the real Pipecat pipeline (Silero VAD, faster-whisper STT, an OpenAI-compatible LLM endpoint, Piper TTS), wired for pipecat's local WebRTC dev runner. Verified against pipecat-ai 1.4.0's actual API — imports and constructs correctly.

## Running the mock API (works anywhere, no GPU needed)

```bash
cd mock-api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest httpx
python3 -m pytest tests/ -v          # 12 passed
uvicorn app:app --reload             # http://localhost:8000
```

## Running the agent's tool-calling tests (works anywhere, no GPU needed)

```bash
cd agent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r ../mock-api/requirements.txt pytest anyio
python3 -m pytest tests/ -v          # 7 passed
```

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

## Demo scenarios to try once it's running

See [docs/demo-build-plan.md](docs/demo-build-plan.md) section 2 for the full scripts. Quick reference against the fixture data in `mock-api/fixtures.py`:

| Say | Reference | Expect |
|---|---|---|
| "What's the status of CW118820?" | CW118820 | In transit, Shanghai → Auckland, ETA 14 July |
| "Is booking CW114402 delayed?" | CW114402 | Delayed — vessel rollover, new ETA 22 July |
| "Has CW119951 cleared customs, can you release it?" | CW119951 | Held for inspection — agent declines to authorize release, offers a broker |
| "I want to dispute an invoice charge" | — | Out of scope — warm handoff |

## What's next (per the demo build plan)

- Week 2: guardrail/prompt tuning against real conversations, reference-number spell-back confirmation, the handoff/agent-console simulation for scenario D
- Week 3: latency pass, dry runs, fallback recording, delivery rehearsal

The production path (real CargoWise integration, NZ/AU hosting, compliance sign-off) is unchanged from [docs/voice-ai-customer-service-plan.md](docs/voice-ai-customer-service-plan.md) — this demo is a subset of that architecture, not a different one.
