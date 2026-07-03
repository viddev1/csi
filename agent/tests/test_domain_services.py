"""Tests for the STT/TTS tuning subclasses (docs/demo-build-plan.md Day 9).

Both pipecat.services.whisper.stt.WhisperSTTService and
pipecat.services.piper.tts.PiperTTSService load their real model in
__init__, so these tests fake out the underlying model classes rather than
constructing the real ones - there's no GPU or internet access here to
actually download faster-whisper/Piper weights, but the override logic
(what gets passed to transcribe()/synthesize()) is exactly what's real and
worth pinning down.
"""

import os
import sys
from dataclasses import dataclass, field

import pytest

AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AGENT_DIR)


class FakeSegment:
    def __init__(self, text, no_speech_prob=0.0):
        self.text = text
        self.no_speech_prob = no_speech_prob


class FakeWhisperModel:
    """Stand-in for faster_whisper.WhisperModel that records how it was called."""

    last_call_kwargs = None

    def __init__(self, model_name, device, compute_type):
        pass

    def transcribe(self, audio, **kwargs):
        FakeWhisperModel.last_call_kwargs = kwargs
        return [FakeSegment("shipment CW118820 status")], object()


@pytest.mark.anyio
async def test_domain_whisper_passes_initial_prompt(monkeypatch):
    import pipecat.services.whisper.stt as whisper_stt_module

    monkeypatch.setattr(whisper_stt_module, "WhisperModel", FakeWhisperModel)

    from domain_stt import DOMAIN_VOCABULARY_PROMPT, DomainWhisperSTTService

    service = DomainWhisperSTTService(
        settings=DomainWhisperSTTService.Settings(model="tiny"), device="cpu"
    )

    audio = b"\x00\x00" * 1600  # 100ms of silence at 16kHz, 16-bit PCM
    frames = [frame async for frame in service.run_stt(audio)]

    assert FakeWhisperModel.last_call_kwargs["initial_prompt"] == DOMAIN_VOCABULARY_PROMPT
    assert len(frames) == 1
    assert frames[0].text.strip() == "shipment CW118820 status"


class FakeAudioChunk:
    def __init__(self, data: bytes):
        self.audio_int16_bytes = data


class FakeVoiceConfig:
    sample_rate = 16000


class FakeVoice:
    last_syn_config = None

    def __init__(self):
        self.config = FakeVoiceConfig()

    def synthesize(self, text, syn_config=None, include_alignments=False):
        FakeVoice.last_syn_config = syn_config
        return iter([FakeAudioChunk(b"\x00\x00")])


@pytest.mark.anyio
async def test_rate_controlled_piper_passes_length_scale(monkeypatch, tmp_path):
    import pipecat.services.piper.tts as piper_tts_module

    monkeypatch.setattr(piper_tts_module, "download_voice", lambda *a, **k: None)
    monkeypatch.setattr(piper_tts_module.PiperVoice, "load", staticmethod(lambda *a, **k: FakeVoice()))

    from domain_tts import RateControlledPiperTTSService

    service = RateControlledPiperTTSService(
        settings=RateControlledPiperTTSService.Settings(voice="en_US-amy-medium"),
        download_dir=tmp_path,
        length_scale=1.1,
    )

    frames = [frame async for frame in service.run_tts("Your shipment is on the water.", "ctx-1")]

    assert FakeVoice.last_syn_config.length_scale == 1.1
    assert len(frames) >= 1


@pytest.fixture
def anyio_backend():
    return "asyncio"
