import json
from pathlib import Path

import pytest

from videotrans.configure import _app_params
from videotrans.configure._app_params import AppParams
from videotrans.configure._default_params import channel_default_params
from videotrans.configure.constants import OPENROUTER_TTS_MODELS
from videotrans.util import help_role

RETIRED_MODEL = "google/gemini-3.1-flash-tts-preview"
REPLACEMENT_MODEL = "google/gemini-3.8-flash-tts"
LITE_MODEL = "google/gemini-3.8-flash-lite-tts"
GEMINI_VOICES = [
    "Zephyr",
    "Puck",
    "Charon",
    "Kore",
    "Fenrir",
    "Leda",
    "Orus",
    "Aoede",
    "Callirrhoe",
    "Autonoe",
    "Enceladus",
    "Iapetus",
    "Umbriel",
    "Algieba",
    "Despina",
    "Erinome",
    "Algenib",
    "Rasalgethi",
    "Laomedeia",
    "Achernar",
    "Alnilam",
    "Schedar",
    "Gacrux",
    "Pulcherrima",
    "Achird",
    "Zubenelgenubi",
    "Vindemiatrix",
    "Sadachbia",
    "Sadaltager",
    "Sulafat",
]


def test_openrouter_tts_models_replace_the_retired_gemini_model():
    models = OPENROUTER_TTS_MODELS.split(",")

    assert RETIRED_MODEL not in models
    assert REPLACEMENT_MODEL in models
    assert LITE_MODEL in models
    assert channel_default_params()["openrouter_tts_model"] == models[0]


@pytest.mark.parametrize("model", [REPLACEMENT_MODEL, LITE_MODEL])
def test_new_gemini_models_have_the_supported_voices(model):
    assert help_role.get_openrouter_role(model) == ["No"] + GEMINI_VOICES


def test_every_openrouter_tts_model_has_one_voice_entry():
    voice_path = (
        Path(help_role.ROOT_DIR) / "videotrans" / "voicejson" / "openrouter.json"
    )
    assert voice_path.is_file()
    voices = json.loads(voice_path.read_text(encoding="utf-8"))
    assert voices

    models = set(OPENROUTER_TTS_MODELS.split(","))
    assert models <= voices.keys()
    assert voices.keys() <= models


def _load_saved_model(monkeypatch, tmp_path, saved_model):
    monkeypatch.setattr(_app_params, "ROOT_DIR", tmp_path.as_posix())
    saved = AppParams._get_defaults()
    saved["openrouter_tts_model"] = saved_model
    json_path = tmp_path / "params.json"
    json_path.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    return AppParams(_json_path=json_path.as_posix()).openrouter_tts_model


def test_retired_saved_openrouter_tts_model_is_migrated(monkeypatch, tmp_path):
    assert _load_saved_model(monkeypatch, tmp_path, RETIRED_MODEL) == REPLACEMENT_MODEL


def test_non_string_saved_openrouter_tts_model_is_kept(monkeypatch, tmp_path):
    assert _load_saved_model(monkeypatch, tmp_path, ["x"]) == ["x"]


@pytest.mark.parametrize(
    "saved_model",
    [LITE_MODEL, "x-ai/grok-voice-tts-1.0", ""],
)
def test_non_retired_saved_openrouter_tts_model_is_kept(
    monkeypatch, tmp_path, saved_model
):
    assert _load_saved_model(monkeypatch, tmp_path, saved_model) == saved_model
