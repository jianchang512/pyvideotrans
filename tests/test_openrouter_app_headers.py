from unittest.mock import MagicMock

import pytest

from videotrans.configure.config import params
from videotrans.configure.constants import OPENROUTER_APP_HEADERS
from videotrans.recognition import _openrouter as recogn_openrouter
from videotrans.translator import _openaicompat
from videotrans.translator._openrouter import OpenRouter
from videotrans.tts import _openrouter as tts_openrouter


def test_app_headers():
    assert OPENROUTER_APP_HEADERS == {
        "HTTP-Referer": "https://pyvideotrans.com",
        "X-Title": "pyVideoTrans",
    }


@pytest.fixture
def post(monkeypatch):
    m = MagicMock()
    m.return_value.json.return_value = {"text": "hello"}
    m.return_value.content = b"mp3"
    monkeypatch.setattr(recogn_openrouter.requests, "post", m)
    monkeypatch.setattr(tts_openrouter.requests, "post", m)
    return m


def _assert_headers(headers, key):
    assert headers["Authorization"] == f"Bearer {key}"
    assert headers["Content-Type"] == "application/json"
    for name, value in OPENROUTER_APP_HEADERS.items():
        assert headers[name] == value


def test_speech_recognition_sends_app_headers(post):
    asr = object.__new__(recogn_openrouter.OpenRouterASR)
    asr.api_key = "sk-or-test"
    asr.model_name = "openai/whisper-1"
    asr.detect_language = "auto"
    asr._audio_to_base64 = lambda file: "AAAA"

    assert asr._req("a.wav") == {"text": "hello"}
    assert post.call_args.args[0] == "https://openrouter.ai/api/v1/audio/transcriptions"
    _assert_headers(post.call_args.kwargs["headers"], "sk-or-test")


def test_dubbing_sends_app_headers(post, monkeypatch, tmp_path):
    monkeypatch.setitem(params, "openrouter_key", "sk-or-test")
    monkeypatch.setattr(tts_openrouter, "vail_file", lambda f: False)
    tts = object.__new__(tts_openrouter.OpenrouterTTS)
    tts.model_name = "openai/gpt-4o-mini-tts"
    tts.speed = 1.0
    tts.convert_to_wav = MagicMock()

    out = str(tmp_path / "0.wav")
    tts._run.__wrapped__(tts, {"text": "hello", "role": "alloy", "filename": out})
    assert post.call_args.args[0] == "https://openrouter.ai/api/v1/audio/speech"
    _assert_headers(post.call_args.kwargs["headers"], "sk-or-test")
    tts.convert_to_wav.assert_called_once_with(out + ".mp3", out)


def test_translation_sends_app_headers(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(_openaicompat, "OpenAI", client)
    trans = object.__new__(OpenRouter)
    trans.api_key = "sk-or-test"
    trans.api_url = "https://openrouter.ai/api/v1"
    trans.extra_body = None

    trans._create_completion({"model": "openai/gpt-4o-mini", "messages": []})
    client.assert_called_once_with(api_key="sk-or-test", base_url="https://openrouter.ai/api/v1")
    create = client.return_value.chat.completions.create
    assert create.call_args.kwargs["extra_headers"] == OPENROUTER_APP_HEADERS
    assert create.call_args.kwargs["model"] == "openai/gpt-4o-mini"
    assert create.call_args.kwargs["extra_body"] is None


def test_other_openai_compatible_channels_send_no_app_headers(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(_openaicompat, "OpenAI", client)
    trans = object.__new__(_openaicompat.OpenAICampat)
    trans.api_key = "sk-test"
    trans.api_url = "https://api.example.com/v1"
    trans.extra_body = None

    trans._create_completion({"model": "m", "messages": []})
    assert "extra_headers" not in client.return_value.chat.completions.create.call_args.kwargs
