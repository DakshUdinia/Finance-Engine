from __future__ import annotations

import logging
import time
from typing import Any

from openai import OpenAI

from app.config import settings
from app.llm import tools as toolreg

logger = logging.getLogger("llm.client")

_RETRYABLE = (429, 500, 502, 503, 504)


class LLMError(RuntimeError):
    pass


def _client() -> OpenAI:
    if not settings.zen_api_key:
        raise LLMError("ZEN_API_KEY is not set; cannot call the model.")
    return OpenAI(api_key=settings.zen_api_key, base_url=settings.zen_base_url)


def chat(
    messages: list[dict],
    tools=None,
    max_tool_rounds: int = 4,
    model: str | None = None,
) -> dict:
    """Run the chat + tool loop. Returns {text, tool_calls_made, usage}."""
    client = _client()
    model = model or settings.zen_model
    tool_schemas = toolreg.TOOL_SCHEMAS if tools is None else tools

    tool_calls_made: list[dict] = []
    attempt = 0
    max_attempts = 1 + 2  # initial + 2 retries

    while True:
        try:
            kwargs: dict[str, Any] = {
                "model": model,
                "messages": messages,
                "timeout": 60,
            }
            if tool_schemas:
                kwargs["tools"] = tool_schemas
                kwargs["tool_choice"] = "auto"
            resp = client.chat.completions.create(**kwargs)
            break
        except Exception as exc:  # noqa: BLE001
            attempt += 1
            if attempt > max_attempts:
                raise LLMError(f"LLM call failed after retries: {exc}") from exc
            logger.warning("LLM call error (attempt %s): %s", attempt, exc)
            time.sleep(2 * attempt)

    def _apply_tool_calls(message) -> None:
        """Append the assistant tool-call message and dispatch each call."""
        messages.append(
            {
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                    }
                    for tc in message.tool_calls
                ],
            }
        )
        for tc in message.tool_calls:
            name = tc.function.name
            try:
                args = __import__("json").loads(tc.function.arguments or "{}")
            except Exception:
                args = {}
            try:
                result = toolreg.dispatch(name, args)
            except Exception as exc:  # noqa: BLE001
                result = {"error": str(exc)}
            tool_calls_made.append({"name": name, "arguments": args, "result": result})
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": __import__("json").dumps(result, default=str),
                }
            )

    msg = resp.choices[0].message
    rounds = 0
    while getattr(msg, "tool_calls", None) and rounds < max_tool_rounds:
        _apply_tool_calls(msg)
        resp = client.chat.completions.create(
            model=model, messages=messages, tools=tool_schemas, tool_choice="auto", timeout=60
        )
        msg = resp.choices[0].message
        rounds += 1

    # If we exhausted the round budget with tool calls still pending, the model
    # never produced a final answer (msg.content would be empty). Process that
    # last batch and force one tool-free completion so we return real text.
    if getattr(msg, "tool_calls", None):
        _apply_tool_calls(msg)
        resp = client.chat.completions.create(
            model=model, messages=messages, tool_choice="none", timeout=60
        )
        msg = resp.choices[0].message

    usage = resp.usage
    return {
        "text": msg.content or "",
        "tool_calls_made": tool_calls_made,
        "usage": {
            "tokens_in": getattr(usage, "prompt_tokens", 0),
            "tokens_out": getattr(usage, "completion_tokens", 0),
        },
    }
