"""CAMB TTS locale selection without API or media calls."""
from typing import Literal, get_args, get_origin

import pytest
from camb.text_to_speech.types.create_stream_tts_request_payload_language import (
    CreateStreamTtsRequestPayloadLanguage,
)
from tenacity import stop_after_attempt, wait_none

from videotrans.tts import _camb


@pytest.fixture(autouse=True)
def isolated_camb(monkeypatch, tmp_path):
    monkeypatch.setattr(_camb, "ROOT_DIR", str(tmp_path))
    monkeypatch.setattr(_camb, "params", {})
    monkeypatch.setattr(_camb.CambTTS._run.retry, "wait", wait_none())
    monkeypatch.setattr(_camb.CambTTS._run.retry, "stop", stop_after_attempt(2))


@pytest.mark.parametrize(
    ("language", "expected_locale"),
    [
        ("pt-br", "pt-br"),
        ("el", "el-gr"),
        ("pt", "pt-pt"),
        ("en", "en-us"),
        ("zh-tw", "zh-tw"),
        ("unknown", "en-us"),
    ],
)
def test_run_sends_expected_locale(monkeypatch, tmp_path, language, expected_locale):
    calls = []

    class TextToSpeech:
        def tts(self, **kwargs):
            calls.append(kwargs)
            return []

    class VoiceCloning:
        @staticmethod
        def list_voices():
            return [{"id": "test-voice"}]

    class CambAI:
        def __init__(self, **kwargs):
            self.text_to_speech = TextToSpeech()
            self.voice_cloning = VoiceCloning()

    monkeypatch.setattr(_camb, "CambAI", CambAI)
    monkeypatch.setattr(_camb, "vail_file", lambda path: False)
    monkeypatch.setattr(_camb.CambTTS, "convert_to_wav", lambda *args: None)

    tts = object.__new__(_camb.CambTTS)
    tts.language = language
    tts.proxy_str = None
    tts._run(
        {
            "filename": str(tmp_path / language),
            "role": "test-role",
            "text": "Test text",
        }
    )

    assert calls[0]["language"] == expected_locale


def test_fixed_locales_are_supported_by_camb_tts():
    literal_members = {
        locale
        for member in get_args(CreateStreamTtsRequestPayloadLanguage)
        if get_origin(member) is Literal
        for locale in get_args(member)
    }
    assert literal_members, "CAMB SDK TTS language literal is empty"
    assert {"pt-br", "el-gr"} <= literal_members
