"""Demo voice agent entry point.

Pipeline: WebRTC (local dev) -> Silero VAD -> faster-whisper STT -> LLM
(tool-calling into the mock CargoWise API) -> Piper TTS -> WebRTC.

Run locally with no external accounts:

    pip install -r requirements.txt
    python bot.py
    # open http://localhost:7860 and click Connect

Swap "webrtc" for "livekit" or a telephony transport in transport_params
below once the mock API is replaced with the real CargoWise middleware -
nothing else in this file changes (see docs/voice-ai-customer-service-plan.md
section 3.2).
"""

from dotenv import load_dotenv
from loguru import logger

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.evals.transport import EvalTransportParams
from pipecat.frames.frames import LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.workers.runner import WorkerRunner

import config
from domain_stt import DomainWhisperSTTService
from domain_tts import RateControlledPiperTTSService
from prompts import SYSTEM_INSTRUCTION
from tools import ALL_TOOLS

load_dotenv(override=True)

transport_params = {
    "webrtc": lambda: TransportParams(
        audio_in_enabled=True,
        audio_out_enabled=True,
        vad_analyzer=SileroVADAnalyzer(),
    ),
    # `python bot.py --transport eval` + `pipecat eval run scenarios/*.yaml`
    # runs the scripted scenarios in ./scenarios against this bot once a real
    # LLM is configured (see docs/demo-build-plan.md section 2).
    "eval": lambda: EvalTransportParams(
        audio_in_enabled=True,
        audio_out_enabled=True,
        vad_analyzer=SileroVADAnalyzer(),
    ),
}


async def run_bot(transport: BaseTransport, runner_args: RunnerArguments):
    logger.info("Starting Mondiale VGL customer service demo bot")

    stt = DomainWhisperSTTService(
        settings=DomainWhisperSTTService.Settings(model=config.WHISPER_MODEL),
        device=config.WHISPER_DEVICE,
    )

    llm = OpenAILLMService(
        base_url=config.LLM_BASE_URL,
        api_key=config.LLM_API_KEY,
        settings=OpenAILLMService.Settings(model=config.LLM_MODEL),
    )

    tts = RateControlledPiperTTSService(
        settings=RateControlledPiperTTSService.Settings(voice=config.PIPER_VOICE),
        length_scale=config.TTS_LENGTH_SCALE,
    )

    context = LLMContext(
        messages=[{"role": "system", "content": SYSTEM_INSTRUCTION}],
        tools=ALL_TOOLS,
    )
    # Barge-in comes for free here: LLMUserAggregatorParams.vad_analyzer wires
    # VAD-triggered speech directly into the aggregator's turn handling, which
    # already reacts to InterruptionFrame (see docs/demo-build-plan.md Day 10).
    # No extra interruption config exists in pipecat-ai 1.4.0 to turn on - this
    # is the same pattern pipecat's own reference bots use.
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(vad_analyzer=SileroVADAnalyzer()),
    )

    pipeline = Pipeline(
        [
            transport.input(),
            stt,
            user_aggregator,
            llm,
            tts,
            transport.output(),
            assistant_aggregator,
        ]
    )

    worker = PipelineWorker(
        pipeline,
        params=PipelineParams(enable_metrics=True, enable_usage_metrics=True),
        idle_timeout_secs=runner_args.pipeline_idle_timeout_secs,
    )

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        logger.info("Caller connected")
        context.add_message(
            {
                "role": "developer",
                "content": (
                    "Greet the caller as Mondiale VGL customer service and ask "
                    "how you can help with their shipment today."
                ),
            }
        )
        await worker.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        logger.info("Caller disconnected")
        await worker.cancel()

    runner = WorkerRunner(handle_sigint=runner_args.handle_sigint)
    await runner.add_workers(worker)
    await runner.run()


async def bot(runner_args: RunnerArguments):
    """Entry point pipecat's dev runner looks for."""
    transport = await create_transport(runner_args, transport_params)
    await run_bot(transport, runner_args)


if __name__ == "__main__":
    from pipecat.runner.run import main

    main()
