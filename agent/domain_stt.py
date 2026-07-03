"""Vocabulary-biased STT for logistics jargon.

pipecat's local WhisperSTTService (pipecat-ai==1.4.0) doesn't expose
faster-whisper's `initial_prompt` through its Settings, so this subclass
overrides run_stt to pass one - a short block of the container/reference
formats and place names most likely to get misheard, per the STT tuning task
in docs/demo-build-plan.md (Day 9). If a future pipecat release adds a
first-class prompt setting, this can be dropped in favor of it - the override
below intentionally mirrors pipecat's own run_stt (see
pipecat.services.whisper.stt.WhisperSTTService.run_stt) rather than changing
its behavior.
"""

import asyncio
from collections.abc import AsyncGenerator

import numpy as np
from loguru import logger
from pipecat.frames.frames import ErrorFrame, Frame, TranscriptionFrame
from pipecat.services.settings import assert_given
from pipecat.services.whisper.stt import WhisperSTTService
from pipecat.utils.time import time_now_iso8601

# Container prefixes, port/place names, and carrier terms that are common in
# these calls and easy for a general-purpose STT model to mangle. This is not
# an exhaustive vocabulary list - faster-whisper's initial_prompt just biases
# the decoder's priors, it doesn't hard-constrain output.
DOMAIN_VOCABULARY_PROMPT = (
    "Freight forwarding customer service call. Booking references look like "
    "CW118820. Container numbers look like MSCU7182204, TCLU5590142, "
    "OOLU4471190. Ports and places mentioned include Auckland, Tauranga, "
    "Wellington, Shanghai, Ningbo, Busan, Hong Kong, Singapore. Container "
    "sizes: 20GP, 40GP, 40HC."
)


class DomainWhisperSTTService(WhisperSTTService):
    """WhisperSTTService with a fixed initial_prompt for logistics vocabulary."""

    def __init__(self, *, initial_prompt: str = DOMAIN_VOCABULARY_PROMPT, **kwargs):
        super().__init__(**kwargs)
        self._initial_prompt = initial_prompt

    async def run_stt(self, audio: bytes) -> AsyncGenerator[Frame, None]:
        if not self._model:
            yield ErrorFrame("Whisper model not available")
            return

        await self.start_processing_metrics()

        audio_float = np.frombuffer(audio, dtype=np.int16).astype(np.float32) / 32768.0

        language = assert_given(self._settings.language)
        segments, _ = await asyncio.to_thread(
            self._model.transcribe,
            audio_float,
            language=language,
            initial_prompt=self._initial_prompt,
        )
        text: str = ""
        no_speech_prob_threshold = assert_given(self._settings.no_speech_prob)
        for segment in segments:
            if (
                no_speech_prob_threshold is not None
                and segment.no_speech_prob < no_speech_prob_threshold
            ):
                text += f"{segment.text} "

        await self.stop_processing_metrics()

        if text:
            await self._handle_transcription(text, True, language)
            logger.debug(f"Transcription: [{text}]")
            yield TranscriptionFrame(text, self._user_id, time_now_iso8601(), language)
