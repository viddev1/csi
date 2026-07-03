"""Environment-driven configuration.

Defaults are chosen so the agent runs entirely self-hosted with no API keys:
faster-whisper for STT and Piper for TTS both run locally. The LLM defaults to
pointing at a local OpenAI-compatible server (e.g. Ollama or vLLM) - set
LLM_BASE_URL/LLM_API_KEY/LLM_MODEL to point at whatever is actually running on
the deployment box. See docs/demo-build-plan.md section 3 for the reasoning.
"""

import os

MOCK_API_BASE_URL = os.environ.get("MOCK_API_BASE_URL", "http://localhost:8000")

# STT - faster-whisper, runs locally, no API key required.
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "distil-medium.en")
WHISPER_DEVICE = os.environ.get("WHISPER_DEVICE", "cpu")

# TTS - Piper, runs locally, no API key required. length_scale > 1.0 speaks
# slower than the voice model's default; a customer service line favors
# clarity over speed. See domain_tts.py.
PIPER_VOICE = os.environ.get("PIPER_VOICE", "en_US-amy-medium")
TTS_LENGTH_SCALE = float(os.environ.get("TTS_LENGTH_SCALE", "1.05"))

# LLM - any OpenAI-compatible endpoint (Ollama, vLLM, or a real hosted API for
# quick local iteration before self-hosting is wired up).
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1")
LLM_API_KEY = os.environ.get("LLM_API_KEY", "not-needed-for-local-servers")
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen2.5:14b-instruct")
