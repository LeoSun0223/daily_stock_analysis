#!/usr/bin/env python3
"""Minimal DeepSeek V4 protocol smoke test for GitHub Actions."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import litellm


def _content_from_response(response: Any) -> str:
    choices = getattr(response, "choices", None) or []
    if not choices:
        return ""
    message = getattr(choices[0], "message", None)
    return str(getattr(message, "content", None) or "")


def _content_from_chunk(chunk: Any) -> str:
    choices = getattr(chunk, "choices", None) or []
    if not choices:
        return ""
    delta = getattr(choices[0], "delta", None)
    return str(getattr(delta, "content", None) or "")


def _safe_error(exc: Exception, api_key: str) -> str:
    return str(exc).replace(api_key, "***")[:1000]


def _run_variant(
    *,
    name: str,
    model: str,
    api_key: str,
    stream: bool,
    disable_thinking: bool,
) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "model": model,
        "api_key": api_key,
        "messages": [
            {"role": "system", "content": "Return only a valid JSON object."},
            {"role": "user", "content": 'Return {"ok": true, "value": 7}.'},
        ],
        "max_tokens": 256,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "stream": stream,
        "timeout": 150,
    }
    if disable_thinking:
        kwargs["extra_body"] = {"thinking": {"type": "disabled"}}

    started = time.monotonic()
    try:
        response = litellm.completion(**kwargs)
        if stream:
            text = "".join(_content_from_chunk(chunk) for chunk in response)
        else:
            text = _content_from_response(response)
        parsed = json.loads(text)
        result = {
            "name": name,
            "ok": bool(parsed.get("ok")),
            "latency_seconds": round(time.monotonic() - started, 2),
            "response_length": len(text),
        }
    except Exception as exc:
        result = {
            "name": name,
            "ok": False,
            "latency_seconds": round(time.monotonic() - started, 2),
            "error_type": type(exc).__name__,
            "error": _safe_error(exc, api_key),
        }
    print(json.dumps(result, ensure_ascii=False))
    return result


def main() -> int:
    api_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    model = os.environ.get("LITELLM_MODEL", "").strip()
    if not api_key or not model:
        raise SystemExit("DEEPSEEK_API_KEY and LITELLM_MODEL are required")

    litellm.suppress_debug_info = True
    variants = [
        ("nonstream_default", False, False),
        ("stream_default", True, False),
        ("nonstream_nonthinking", False, True),
        ("stream_nonthinking", True, True),
    ]
    results = [
        _run_variant(
            name=name,
            model=model,
            api_key=api_key,
            stream=stream,
            disable_thinking=disable_thinking,
        )
        for name, stream, disable_thinking in variants
    ]
    Path("deepseek-smoke-results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return 0 if all(result["ok"] for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
