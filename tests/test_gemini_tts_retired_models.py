import base64
import io
import json
import wave
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from videotrans.configure import _app_params
from videotrans.configure._app_params import AppParams
from videotrans.configure._default_params import channel_default_params
from videotrans.configure.config import params
from videotrans.configure.constants import GEMINI_TTS_MODELS
from videotrans.tts import _geminitts
from videotrans.tts._geminitts import GEMINITTS

# shut down on 2026-12-18 without auto-routing (Gemini API deprecations page)
RETIRED_GEMINI_TTS_MODELS = (
    "gemini-3.1-flash-tts-preview",
    "gemini-2.5-flash-preview-tts",
    "gemini-2.5-pro-preview-tts",
)


def test_gemini_tts_default_uses_the_active_model():
    assert channel_default_params()["gemini_tts_model"] == "gemini-3.8-flash-tts"
    assert AppParams._get_defaults()["gemini_tts_model"] == "gemini-3.8-flash-tts"
    assert GEMINI_TTS_MODELS == "gemini-3.8-flash-tts"
    assert not set(RETIRED_GEMINI_TTS_MODELS) & set(GEMINI_TTS_MODELS.split(","))


@pytest.mark.parametrize("saved_model", RETIRED_GEMINI_TTS_MODELS)
def test_retired_saved_gemini_tts_model_is_migrated(
    monkeypatch, tmp_path, saved_model
):
    assert _load_saved_model(monkeypatch, tmp_path, saved_model) == (
        "gemini-3.8-flash-tts"
    )


@pytest.mark.parametrize(
    "saved_model",
    ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts", ""],
)
def test_non_retired_saved_gemini_tts_model_is_kept(
    monkeypatch, tmp_path, saved_model
):
    assert _load_saved_model(monkeypatch, tmp_path, saved_model) == saved_model


def _load_saved_model(monkeypatch, tmp_path, saved_model):
    monkeypatch.setattr(_app_params, "ROOT_DIR", tmp_path.as_posix())
    saved = AppParams._get_defaults()
    saved["gemini_tts_model"] = saved_model
    json_path = tmp_path / "params.json"
    json_path.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    return AppParams(_json_path=json_path.as_posix()).gemini_tts_model


def _wav_bytes(frames):
    output = io.BytesIO()
    with wave.open(output, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(24000)
        wav_file.writeframes(frames)
    return output.getvalue()


def _generate(monkeypatch, tmp_path, audio, model):
    create = Mock(
        return_value=SimpleNamespace(
            output_audio=SimpleNamespace(data=base64.b64encode(audio).decode())
        )
    )
    client = SimpleNamespace(interactions=SimpleNamespace(create=create))
    monkeypatch.setattr(_geminitts.genai, "Client", lambda **kwargs: client)
    monkeypatch.setitem(params, "gemini_key", "test-key")
    tts = GEMINITTS.__new__(GEMINITTS)
    tts.proxy_str = ""
    output = tmp_path / "speech.wav"
    tts.generate_tts_segment("hello", "Kore", model, output.as_posix())
    assert create.call_args.kwargs["model"] == model
    return output


def test_complete_wav_is_written_unchanged(monkeypatch, tmp_path):
    frames = b"\x01\x00\xfe\xff\x34\x12\xcc\xed"
    audio = _wav_bytes(frames)

    output = _generate(
        monkeypatch, tmp_path, audio, model="gemini-3.8-flash-tts"
    )

    assert output.read_bytes() == audio
    with wave.open(output.as_posix(), "rb") as wav_file:
        assert wav_file.getnchannels() == 1
        assert wav_file.getsampwidth() == 2
        assert wav_file.getframerate() == 24000
        assert wav_file.readframes(wav_file.getnframes()) == frames


def test_raw_pcm_is_wrapped_in_wav(monkeypatch, tmp_path):
    frames = b"\x01\x00\xfe\xff\x34\x12\xcc\xed"

    output = _generate(
        monkeypatch, tmp_path, frames, model="custom-gemini-tts-model"
    )

    with wave.open(output.as_posix(), "rb") as wav_file:
        assert wav_file.getnchannels() == 1
        assert wav_file.getsampwidth() == 2
        assert wav_file.getframerate() == 24000
        assert wav_file.readframes(wav_file.getnframes()) == frames
