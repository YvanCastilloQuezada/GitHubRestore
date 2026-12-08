from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


class LlamaCppError(RuntimeError):
    pass


class LlamaCppClient:
    """Cliente OpenAI-compatible para llama.cpp /v1/chat/completions."""

    def __init__(
        self,
        base_url: str,
        model: str,
        timeout: float = 180.0,
        max_response_bytes: int = 8_000_000,
    ):
        if not isinstance(base_url, str):
            raise ValueError("llama.cpp endpoint must be local")

        parsed = urllib.parse.urlsplit(base_url)

        if (
            parsed.scheme != "http"
            or parsed.hostname not in {"127.0.0.1", "localhost"}
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or not parsed.path.rstrip("/").endswith("/v1")
        ):
            raise ValueError(
                "llama.cpp endpoint must use http://127.0.0.1 or "
                "http://localhost and end in /v1"
            )

        if not isinstance(model, str) or not model.strip():
            raise ValueError("model identifier is required")

        if timeout <= 0:
            raise ValueError("timeout must be positive")

        if max_response_bytes < 1024:
            raise ValueError("max_response_bytes must be at least 1024")

        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = float(timeout)
        self.max_response_bytes = int(max_response_bytes)

    def chat_completion(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = None,
        parallel_tool_calls: bool = False,
    ) -> dict[str, Any]:
        if not isinstance(messages, list) or not messages:
            raise ValueError("messages must be a non-empty list")

        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }

        if tools is not None:
            body["tools"] = tools
            body["parallel_tool_calls"] = parallel_tool_calls

        if tool_choice is not None:
            body["tool_choice"] = tool_choice

        request = urllib.request.Request(
            self.base_url + "/chat/completions",
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read(self.max_response_bytes + 1)

            if len(raw) > self.max_response_bytes:
                raise LlamaCppError("LLAMA_CPP_RESPONSE_TOO_LARGE")

            payload: Any = json.loads(raw.decode("utf-8"))

        except urllib.error.HTTPError as exc:
            detail = exc.read(2000).decode("utf-8", "replace")
            raise LlamaCppError(
                f"LLAMA_CPP_HTTP_{exc.code}: {detail}"
            ) from exc

        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise LlamaCppError(
                f"LLAMA_CPP_CONNECTION_ERROR: {exc}"
            ) from exc

        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise LlamaCppError(
                f"LLAMA_CPP_INVALID_RESPONSE: {exc}"
            ) from exc

        try:
            choice = payload["choices"][0]
            message = choice["message"]
            finish_reason = choice.get("finish_reason")
        except (TypeError, KeyError, IndexError) as exc:
            raise LlamaCppError(
                "LLAMA_CPP_RESPONSE_SCHEMA_INVALID"
            ) from exc

        if not isinstance(message, dict):
            raise LlamaCppError("LLAMA_CPP_MESSAGE_SCHEMA_INVALID")

        content = message.get("content")
        if content is not None and not isinstance(content, str):
            raise LlamaCppError("LLAMA_CPP_CONTENT_SCHEMA_INVALID")

        tool_calls = message.get("tool_calls", [])
        if tool_calls is None:
            tool_calls = []

        if not isinstance(tool_calls, list):
            raise LlamaCppError("LLAMA_CPP_TOOL_CALLS_SCHEMA_INVALID")

        if finish_reason == "length":
            raise LlamaCppError("LLAMA_CPP_RESPONSE_INCOMPLETE")

        if finish_reason not in {"stop", "tool_calls"}:
            raise LlamaCppError("LLAMA_CPP_FINISH_REASON_INVALID")

        if finish_reason == "tool_calls":
            if not tool_calls:
                raise LlamaCppError("LLAMA_CPP_MISSING_TOOL_CALLS")
        else:
            if tool_calls:
                raise LlamaCppError(
                    "LLAMA_CPP_UNEXPECTED_TOOL_CALLS_WITH_STOP"
                )
            if not isinstance(content, str) or not content.strip():
                raise LlamaCppError("LLAMA_CPP_EMPTY_FINAL_RESPONSE")

        return {
            "content": content or "",
            "tool_calls": tool_calls,
            "finish_reason": finish_reason,
            "role": message.get("role", "assistant"),
            "model": payload.get("model", self.model),
        }

    def chat(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 2048,
    ) -> str:
        """Interfaz textual compatible con el runtime anterior."""
        result = self.chat_completion(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        if result["finish_reason"] != "stop":
            raise LlamaCppError(
                "LLAMA_CPP_TEXT_CHAT_NOT_FINISHED"
            )

        if result["tool_calls"]:
            raise LlamaCppError(
                "LLAMA_CPP_UNEXPECTED_TOOL_CALLS_IN_TEXT_CHAT"
            )

        content = result["content"]
        if not content.strip():
            raise LlamaCppError("LLAMA_CPP_EMPTY_RESPONSE")

        return content.strip()
