"""Piper TTS with a configurable speaking rate.

pipecat's PiperTTSService (pipecat-ai==1.4.0) calls `PiperVoice.synthesize(text)`
with no `syn_config`, so speaking rate always uses the voice model's default.
Phone audio and a customer service context both favor speaking slightly
slower and more clearly than a voice model's default - this subclass passes
piper's own `SynthesisConfig(length_scale=...)` to control that, per the TTS
tuning task in docs/demo-build-plan.md (Day 9). The override mirrors
pipecat.services.piper.tts.PiperTTSService.run_tts rather than changing its
behavior otherwise.
"""

import asyncio
from collections.abc import AsyncIterator

from loguru import logger
from pipecat.frames.frames import ErrorFrame, Frame
from pipecat.services.piper.tts import PiperTTSService
from pipecat.utils.tracing.service_decorators import traced_tts

# > 1.0 speaks slower than the voice model's default, < 1.0 speaks faster.
DEFAULT_LENGTH_SCALE = 1.05


class RateControlledPiperTTSService(PiperTTSService):
    """PiperTTSService with a fixed speaking-rate (length_scale)."""

    def __init__(self, *, length_scale: float = DEFAULT_LENGTH_SCALE, **kwargs):
        super().__init__(**kwargs)
        self._length_scale = length_scale

    @traced_tts
    async def run_tts(self, text: str, context_id: str) -> AsyncIterator[Frame]:
        from piper.config import SynthesisConfig

        def async_next(it):
            try:
                return next(it)
            except StopIteration:
                return None

        async def async_iterator(iterator) -> AsyncIterator[bytes]:
            while True:
                item = await asyncio.to_thread(async_next, iterator)
                if item is None:
                    return
                yield item.audio_int16_bytes

        logger.debug(f"{self}: Generating TTS [{text}] at length_scale={self._length_scale}")

        try:
            await self.start_tts_usage_metrics(text)
            syn_config = SynthesisConfig(length_scale=self._length_scale)

            async for frame in self._stream_audio_frames_from_iterator(
                async_iterator(self._voice.synthesize(text, syn_config=syn_config)),
                in_sample_rate=self._voice.config.sample_rate,
                context_id=context_id,
            ):
                await self.stop_ttfb_metrics()
                yield frame
        except Exception as e:
            logger.error(f"{self} exception: {e}")
            yield ErrorFrame(error=f"Unknown error occurred: {e}")
        finally:
            logger.debug(f"{self}: Finished TTS [{text}]")
            await self.stop_ttfb_metrics()
