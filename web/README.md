# Branded demo web page

A small Vite + vanilla-JS client (docs/demo-build-plan.md Day 11), built against pipecat's real `@pipecat-ai/client-js` + `@pipecat-ai/small-webrtc-transport` (the same client SDK behind pipecat's own prebuilt UI). It talks to `agent/bot.py`'s `/start` endpoint.

Beyond a plain call-and-transcript UI, it makes the pipeline visible instead of a black box:

- **Live transcript** — caller and agent turns as they happen (`onUserTranscript` / `onBotLlmText`).
- **Turn latency badge** — measured client-side from the moment VAD detects the caller stopped talking (`onUserStoppedSpeaking`) to the bot's first audible word (`onBotTtsStarted`) - the same "mouth-to-ear" metric the build plan targets (<800ms production, <1.5s demo).
- **Active tool-call indicator** — shows which CargoWise (mocked) lookup is running (`onLLMFunctionCallStarted`/`Stopped`), so a stakeholder watching sees it's really doing a lookup, not improvising.
- **Events feed** — a raw log of RTVI events and per-processor TTFB metrics (`onMetrics`), for a technical audience.

This works because `PipelineWorker` in `agent/bot.py` auto-enables RTVI support (`enable_rtvi=True` is the pipecat default) - nothing extra needed on the Python side for these events to reach the browser.

## Running it

Needs Node.js/npm and a running `agent/bot.py` (see the root README for what that in turn needs).

```bash
cd web
npm install
cp .env.example .env      # points at http://localhost:7860/start by default
npm run dev                # opens a local dev server
```

`npm run build` produces a static `dist/` you could serve from anywhere alongside the bot. A production build has been verified to compile cleanly (139 modules, no errors) - actual in-browser behavior (the WebRTC call itself) hasn't been exercised here since this sandbox has no browser and no audio-capable bot to connect to yet (see the root README's GPU/internet caveat).
