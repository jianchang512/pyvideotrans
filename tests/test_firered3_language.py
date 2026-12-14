import sys
from unittest.mock import MagicMock

import pytest

try:
    import gradio_client  # noqa: F401
except ImportError:
    sys.modules["gradio_client"] = MagicMock()

from videotrans.configure._languages_dict import LANG_CODE, LANGUAGE_FIRERED3
from videotrans.tts import _firered3tts


def test_firered3_language_keys_match_app_language_codes():
    assert LANGUAGE_FIRERED3, "LANGUAGE_FIRERED3 must not be empty"
    assert LANG_CODE, "LANG_CODE must not be empty"

    app_language_prefixes = {code.split("-")[0] for code in LANG_CODE}
    assert LANGUAGE_FIRERED3.keys() <= app_language_prefixes
    assert LANGUAGE_FIRERED3["cs"] == "Czech"


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("cs", "Czech"),
        ("en", "English"),
        ("zh-cn", "Chinese"),
        ("unsupported", "Auto-detect"),
    ],
)
def test_firered3_run_maps_app_language(monkeypatch, language, expected):
    tts = object.__new__(_firered3tts.FireRed3TTS)
    tts.language = language
    captured = {}

    monkeypatch.setattr(_firered3tts, "vail_file", lambda filename: False)
    monkeypatch.setattr(_firered3tts, "handle_file", lambda filename: filename)
    monkeypatch.setattr(tts, "get_ref_wav", lambda data_item: ("ref.wav", "Reference"))
    monkeypatch.setattr(
        tts,
        "_send",
        lambda kwargs, data_item: captured.update(kwargs) or "sent",
    )

    result = tts._run({"filename": "out.wav", "text": "Hello"})

    assert result == "sent"
    assert captured["language"] == expected
