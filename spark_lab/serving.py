"""OpenAI-compatible client for self-hosted or hosted muse spark open.

Self-host with vllm or sglang behind an OpenAI-compatible ``/v1`` endpoint,
or point at a hosted provider that speaks the same chat-completions shape.
Every call takes an injected ``runner`` so tests never touch the network.
"""

from __future__ import annotations

import json
import os
import time
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError

DEFAULT_ENDPOINT = "http://127.0.0.1:8000/v1"
DEFAULT_MODEL = "muse-spark-open"

RETRYABLE_STATUS = (429, 500, 502, 503, 504)


class SparkError(RuntimeError):
    """One failed spark api attempt."""

    def __init__(self, message: str, *, status: int | None, retryable: bool):
        super().__init__(message)
        self.status = status
        self.retryable = retryable


@dataclass(frozen=True)
class Reply:
    text: str
    usage: dict[str, Any]
    stop_reason: str
    seconds: float
    model: str = ""


def resolve_endpoint() -> str:
    return os.environ.get("SPARK_ENDPOINT", DEFAULT_ENDPOINT)


def resolve_model() -> str:
    return os.environ.get("SPARK_MODEL", DEFAULT_MODEL)


def build_request(
    messages: list[dict[str, Any]],
    *,
    model: str = DEFAULT_MODEL,
    max_tokens: int = 1024,
    temperature: float = 1.0,
) -> dict[str, Any]:
    return {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }


def parse_reply(payload: dict[str, Any], seconds: float = 0.0) -> Reply:
    choice = (payload.get("choices") or [{}])[0] or {}
    message = choice.get("message") or {}
    content = message.get("content") or ""
    if isinstance(content, list):
        content = "\n".join(part.get("text", "") for part in content if isinstance(part, dict))
    return Reply(
        text=str(content).strip(),
        usage=payload.get("usage") or {},
        stop_reason=str(choice.get("finish_reason") or ""),
        seconds=seconds,
        model=str(payload.get("model", "")),
    )


def cost_usd(usage: dict[str, Any], *, input_rate: float, output_rate: float) -> float | None:
    """Price one reply from explicit per-endpoint rates (usd per million tokens).

    unknown token counts price as None, never a measured-looking zero.
    """
    usage = usage or {}
    prompt = usage.get("prompt_tokens")
    completion = usage.get("completion_tokens")
    if prompt is None or completion is None:
        return None
    return prompt / 1_000_000 * input_rate + completion / 1_000_000 * output_rate


def local_cost_usd(seconds: float, *, gpu_hourly_usd: float) -> float:
    """Imputed self-host cost from wall time and a caller-supplied GPU hour rate."""
    return max(0.0, seconds) / 3600 * gpu_hourly_usd


def metered_row(
    reply: Reply,
    *,
    gpu_memory_gb: float | None = None,
    cost_usd_value: float | None = None,
    context_sha256: str | None = None,
    passed: bool | None = None,
) -> dict[str, Any]:
    """Build one ledger-grade row. Unknown stays None, never zero."""
    reply_usage = reply.usage or {}
    raw_prompt = reply_usage.get("prompt_tokens")
    raw_completion = reply_usage.get("completion_tokens")
    prompt = int(raw_prompt) if raw_prompt is not None else None
    completion = int(raw_completion) if raw_completion is not None else None
    gen_s = reply.seconds if reply.seconds > 0 else None
    tps = completion / gen_s if gen_s and completion else None
    return {
        "model": reply.model or None,
        "passed": passed,
        "wall_s": round(reply.seconds, 3) if reply.seconds > 0 else None,
        "startup_s": None,
        "input_tokens": prompt,
        "output_tokens": completion,
        "tokens_per_second": tps,
        "gpu_memory_gb": gpu_memory_gb,
        "cost_usd": cost_usd_value,
        "context_sha256": context_sha256,
    }


def retryable_status(status: int | None) -> bool:
    return status is not None and status in RETRYABLE_STATUS


def default_runner(
    request: dict[str, Any], *, endpoint: str, api_key: str | None, timeout_s: float
) -> tuple[int, dict[str, Any]]:
    """POST one chat-completions request with the standard library only."""
    body = json.dumps(request).encode("utf-8")
    http_request = urllib.request.Request(
        f"{endpoint.rstrip('/')}/chat/completions",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    if api_key:
        http_request.add_header("Authorization", f"Bearer {api_key}")
    try:
        with urllib.request.urlopen(http_request, timeout=timeout_s) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        try:
            payload = json.loads(exc.read().decode("utf-8"))
        except (ValueError, OSError):
            payload = {"error": str(exc)}
        return exc.code, payload
    except (URLError, TimeoutError, OSError) as exc:
        raise SparkError(f"spark request failed: {exc}", status=None, retryable=True) from exc


def invoke(
    messages: list[dict[str, Any]],
    *,
    endpoint: str = DEFAULT_ENDPOINT,
    model: str = DEFAULT_MODEL,
    api_key: str | None = None,
    max_tokens: int = 1024,
    temperature: float = 1.0,
    timeout_s: float = 120.0,
    max_attempts: int = 3,
    backoff_s: float = 2.0,
    sleep: Callable[[float], None] | None = None,
    runner: Callable[..., tuple[int, dict[str, Any]]] | None = None,
) -> Reply:
    """POST chat completions with retries on transient failures only.

    ``runner`` owns the http layer and returns ``(status, payload)``; the
    default runner posts with urllib. No credential is read, written, or
    logged here: the caller passes ``api_key`` straight through.
    """
    run = runner or default_runner
    wait = sleep or time.sleep
    request = build_request(messages, model=model, max_tokens=max_tokens, temperature=temperature)
    started = time.monotonic()
    last_error: SparkError | None = None
    for attempt in range(1, max_attempts + 1):
        status, payload = run(request, endpoint=endpoint, api_key=api_key, timeout_s=timeout_s)
        if status == 200:
            return parse_reply(payload, time.monotonic() - started)
        detail = str(payload.get("error", payload))[-500:]
        retryable = retryable_status(status)
        last_error = SparkError(
            f"spark chat completions attempt {attempt} failed with {status}: {detail}",
            status=status,
            retryable=retryable,
        )
        if not retryable or attempt == max_attempts:
            raise last_error
        wait(backoff_s * attempt)
    raise last_error  # pragma: no cover - loop always raises first
