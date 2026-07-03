"""A deterministic, OpenAI-compatible chat-completions stub.

This is not a language model - it pattern-matches the caller's message well
enough to decide which tool a real LLM *should* call for each of the four
demo scenarios, so the scenario tests in tests/test_scenarios_e2e.py can
drive the real pipecat pipeline (OpenAILLMService, tool execution, our real
tools.py, the real mock-api) end-to-end without needing GPU/API-key access.

It proves the plumbing - the right tool gets called with the right arguments
and the result flows back through the pipeline - not conversation quality.
Conversation quality (wording, tone, whether the guardrail phrasing actually
sounds right) needs a real LLM and is exactly what Week 3's dry runs are for
(see docs/demo-build-plan.md).

pipecat's OpenAILLMService always requests `stream=True`, so this returns a
Server-Sent Events stream of `chat.completion.chunk` objects rather than a
single JSON body - a plain non-streaming response would just hang the client.
"""

import json
import re
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI(title="fake-llm (OpenAI-compatible stub)")

REFERENCE_RE = re.compile(r"\bCW\d{5,6}\b", re.IGNORECASE)
CONTAINER_RE = re.compile(r"\b[A-Z]{4}\d{6,7}\b", re.IGNORECASE)


def _last_user_text(messages: list[dict]) -> str:
    for message in reversed(messages):
        if message.get("role") == "user":
            return message.get("content") or ""
    return ""


def _has_tool_result(messages: list[dict]) -> bool:
    return any(m.get("role") == "tool" for m in messages)


def _tool_call(name: str, arguments: dict) -> dict:
    return {
        "id": f"call_{uuid.uuid4().hex[:12]}",
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(arguments)},
    }


def _decide_tool_call(user_text: str) -> dict | None:
    text = user_text.lower()
    reference_match = REFERENCE_RE.search(user_text)
    container_match = CONTAINER_RE.search(user_text)

    if any(word in text for word in ("dispute", "invoice", "charge", "billing")):
        return _tool_call(
            "transfer_to_human",
            {"reason": "billing_dispute", "summary": user_text},
        )

    if any(word in text for word in ("customs", "clear", "release")) and reference_match:
        return _tool_call(
            "get_customs_clearance_status", {"reference_no": reference_match.group(0).upper()}
        )

    if container_match and not reference_match:
        return _tool_call("get_container_status", {"container_no": container_match.group(0).upper()})

    if reference_match:
        return _tool_call("get_shipment_status", {"reference_no": reference_match.group(0).upper()})

    return None


def _sse(chunk: dict) -> str:
    return f"data: {json.dumps(chunk)}\n\n"


def _stream_response(messages: list[dict]):
    """Yields the SSE chunk sequence for one chat-completions call."""
    completion_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
    created = int(time.time())
    base = {"id": completion_id, "object": "chat.completion.chunk", "created": created, "model": "fake-llm"}

    if _has_tool_result(messages):
        tool_message = next(m for m in reversed(messages) if m.get("role") == "tool")
        text = f"Here's what I found: {tool_message.get('content')}"
        yield _sse({**base, "choices": [{"index": 0, "delta": {"role": "assistant", "content": text}, "finish_reason": None}]})
        yield _sse({**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
        yield _sse({**base, "choices": [], "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}})
        yield "data: [DONE]\n\n"
        return

    tool_call = _decide_tool_call(_last_user_text(messages))
    if tool_call is not None:
        delta_tool_call = {
            "index": 0,
            "id": tool_call["id"],
            "type": "function",
            "function": {"name": tool_call["function"]["name"], "arguments": tool_call["function"]["arguments"]},
        }
        yield _sse({**base, "choices": [{"index": 0, "delta": {"role": "assistant", "tool_calls": [delta_tool_call]}, "finish_reason": None}]})
        yield _sse({**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]})
        yield _sse({**base, "choices": [], "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}})
        yield "data: [DONE]\n\n"
        return

    yield _sse({**base, "choices": [{"index": 0, "delta": {"role": "assistant", "content": "How can I help with your shipment today?"}, "finish_reason": None}]})
    yield _sse({**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
    yield _sse({**base, "choices": [], "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}})
    yield "data: [DONE]\n\n"


@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    body = await request.json()
    messages = body.get("messages", [])
    return StreamingResponse(_stream_response(messages), media_type="text/event-stream")
