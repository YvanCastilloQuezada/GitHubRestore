import json
from unittest.mock import Mock

import pytest

from are.copilot.llama_cpp import LlamaCppClient, LlamaCppError


def make_client():
    return LlamaCppClient(
        "http://127.0.0.1:11800/v1",
        "test-model",
    )


class FakeHTTPResponse:
    def __init__(self, payload):
        self.raw = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.raw[:size]


def response(finish_reason="stop", content="Respuesta válida",
             tool_calls=None):
    return {
        "model": "test-model",
        "choices": [{
            "message": {
                "role": "assistant",
                "content": content,
                "tool_calls": tool_calls or [],
            },
            "finish_reason": finish_reason,
        }],
    }


def install_response(monkeypatch, payload):
    monkeypatch.setattr(
        "are.copilot.llama_cpp.urllib.request.urlopen",
        lambda *args, **kwargs: FakeHTTPResponse(payload),
    )


def test_accepts_complete_text_response(monkeypatch):
    install_response(monkeypatch, response())

    result = make_client().chat_completion(
        [{"role": "user", "content": "Hola"}]
    )

    assert result["finish_reason"] == "stop"
    assert result["content"] == "Respuesta válida"
    assert result["tool_calls"] == []


def test_accepts_valid_tool_call_response(monkeypatch):
    call = {
        "id": "call-1",
        "type": "function",
        "function": {
            "name": "repository_status",
            "arguments": '{"repository":"/tmp/repo"}',
        },
    }
    install_response(
        monkeypatch,
        response("tool_calls", "", [call]),
    )

    result = make_client().chat_completion(
        [{"role": "user", "content": "Consulta"}]
    )

    assert result["finish_reason"] == "tool_calls"
    assert len(result["tool_calls"]) == 1


def test_rejects_length_as_incomplete(monkeypatch):
    install_response(
        monkeypatch,
        response("length", "Respuesta truncada"),
    )

    with pytest.raises(
        LlamaCppError,
        match="LLAMA_CPP_RESPONSE_INCOMPLETE",
    ):
        make_client().chat_completion(
            [{"role": "user", "content": "Consulta"}]
        )


@pytest.mark.parametrize("finish_reason", [None, "unknown", "content_filter"])
def test_rejects_missing_or_unknown_finish_reason(
    monkeypatch, finish_reason
):
    install_response(
        monkeypatch,
        response(finish_reason, "Respuesta"),
    )

    with pytest.raises(
        LlamaCppError,
        match="LLAMA_CPP_FINISH_REASON_INVALID",
    ):
        make_client().chat_completion(
            [{"role": "user", "content": "Consulta"}]
        )


def test_rejects_tool_calls_without_calls(monkeypatch):
    install_response(
        monkeypatch,
        response("tool_calls", ""),
    )

    with pytest.raises(
        LlamaCppError,
        match="LLAMA_CPP_MISSING_TOOL_CALLS",
    ):
        make_client().chat_completion(
            [{"role": "user", "content": "Consulta"}]
        )


def test_rejects_tool_calls_with_stop(monkeypatch):
    call = {
        "id": "call-1",
        "type": "function",
        "function": {
            "name": "repository_status",
            "arguments": "{}",
        },
    }
    install_response(
        monkeypatch,
        response("stop", "Respuesta", [call]),
    )

    with pytest.raises(
        LlamaCppError,
        match="LLAMA_CPP_UNEXPECTED_TOOL_CALLS_WITH_STOP",
    ):
        make_client().chat_completion(
            [{"role": "user", "content": "Consulta"}]
        )


def test_rejects_empty_text_response(monkeypatch):
    install_response(monkeypatch, response("stop", "   "))

    with pytest.raises(
        LlamaCppError,
        match="LLAMA_CPP_EMPTY_FINAL_RESPONSE",
    ):
        make_client().chat_completion(
            [{"role": "user", "content": "Consulta"}]
        )


def test_text_chat_rejects_tool_call_response(monkeypatch):
    call = {
        "id": "call-1",
        "type": "function",
        "function": {
            "name": "repository_status",
            "arguments": "{}",
        },
    }
    install_response(
        monkeypatch,
        response("tool_calls", "", [call]),
    )

    with pytest.raises(
        LlamaCppError,
        match="LLAMA_CPP_TEXT_CHAT_NOT_FINISHED",
    ):
        make_client().chat(
            [{"role": "user", "content": "Consulta"}]
        )
