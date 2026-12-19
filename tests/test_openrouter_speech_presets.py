from unittest.mock import MagicMock

import pytest

from videotrans.configure.config import params
from videotrans.configure.constants import (
    OPENROUTER_ASR_MODELS,
    OPENROUTER_TTS_MODELS,
    OPENROUTER_TTS_WAV_MODELS,
)
from videotrans.recognition import OPENROUTER_API, get_model_by_type
from videotrans.tts import _openrouter as tts_openrouter

# OpenRouter no longer serves these model IDs
RETIRED_ASR_MODELS = ["x-ai/grok-stt-1.0", "qwen/qwen3-asr-flash-2026-02-10"]
RETIRED_TTS_MODELS = ["deepgram/flux-tts:free"]


def test_speech_presets_drop_retired_models():
    asr = OPENROUTER_ASR_MODELS.split(",")
    tts = OPENROUTER_TTS_MODELS.split(",")
    for model in RETIRED_ASR_MODELS:
        assert model not in asr
    for model in RETIRED_TTS_MODELS:
        assert model not in tts
    assert "x-ai/grok-stt-2.0" in asr
    assert "qwen/qwen-audio-3.1-asr-flash" in asr
    assert "deepgram/flux-tts" in tts


def test_speech_presets_have_no_empty_or_duplicate_entries():
    asr = get_model_by_type(OPENROUTER_API)
    tts = OPENROUTER_TTS_MODELS.split(",")
    for models in (asr, tts):
        assert all(models)
        assert len(models) == len(set(models))


def test_wav_models_are_tts_presets():
    wav_models = OPENROUTER_TTS_WAV_MODELS.split(",")
    assert wav_models == ["google/gemini-3.8-flash-tts", "google/gemini-3.8-flash-lite-tts"]
    assert set(wav_models) <= set(OPENROUTER_TTS_MODELS.split(","))


@pytest.fixture
def post(monkeypatch):
    m = MagicMock()
    m.return_value.content = b"audio"
    monkeypatch.setattr(tts_openrouter.requests, "post", m)
    monkeypatch.setitem(params, "openrouter_key", "sk-or-test")
    monkeypatch.setattr(tts_openrouter, "vail_file", lambda f: False)
    return m


def _dub(model, tmp_path):
    tts = object.__new__(tts_openrouter.OpenrouterTTS)
    tts.model_name = model
    tts.speed = 1.0
    tts.convert_to_wav = MagicMock()
    out = str(tmp_path / "0.wav")
    tts._run.__wrapped__(tts, {"text": "hello", "role": "Kore", "filename": out})
    return tts, out


@pytest.mark.parametrize("model", ["google/gemini-3.8-flash-tts", "google/gemini-3.8-flash-lite-tts"])
def test_gemini_dubbing_requests_wav(post, tmp_path, model):
    tts, out = _dub(model, tmp_path)
    assert post.call_args.kwargs["json"]["response_format"] == "wav"
    assert (tmp_path / "0.wav.wav").read_bytes() == b"audio"
    tts.convert_to_wav.assert_called_once_with(out + ".wav", out)


@pytest.mark.parametrize("model", ["hexgrad/kokoro-82m", "elevenlabs/eleven-v3"])
def test_other_dubbing_models_keep_requesting_mp3(post, tmp_path, model):
    tts, out = _dub(model, tmp_path)
    assert post.call_args.kwargs["json"]["response_format"] == "mp3"
    assert (tmp_path / "0.wav.mp3").read_bytes() == b"audio"
    tts.convert_to_wav.assert_called_once_with(out + ".mp3", out)
