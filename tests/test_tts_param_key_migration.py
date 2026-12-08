import json

import pytest

from videotrans.configure._app_params import RETIRED_GEMINI_TTS_MODELS, AppParams
from videotrans.configure._app_settings import AppSettings
from videotrans.configure.constants import OPENAITTS_TTS_MODELS


@pytest.mark.parametrize(
    ("old_key", "new_key"),
    [
        ("bailian_ttsmodel", "bailian_tts_model"),
        ("fishaudio_model", "fishaudio_tts_model"),
        ("gemini_ttsmodel", "gemini_tts_model"),
        ("openaitts_model", "openaitts_tts_model"),
        ("xiaomi_ttsmodel", "xiaomi_tts_model"),
        ("elevenlabstts_model", "elevenlabs_tts_model"),
    ],
)
def test_saved_tts_model_key_is_moved(tmp_path, old_key, new_key):
    json_path = tmp_path / "params.json"
    json_path.write_text(json.dumps({old_key: "saved-model"}), encoding="utf-8")

    params = AppParams(_json_path=json_path.as_posix())
    saved = json.loads(json_path.read_text(encoding="utf-8"))

    assert params.get(new_key) == "saved-model"
    assert params.get(old_key) is None
    assert saved[new_key] == "saved-model"
    assert old_key not in saved


def test_saved_new_tts_model_key_wins_and_old_key_is_dropped(tmp_path):
    json_path = tmp_path / "params.json"
    json_path.write_text(
        json.dumps(
            {
                "openaitts_model": "old-key-model",
                "openaitts_tts_model": "new-key-model",
            }
        ),
        encoding="utf-8",
    )

    params = AppParams(_json_path=json_path.as_posix())
    saved = json.loads(json_path.read_text(encoding="utf-8"))

    assert params.openaitts_tts_model == "new-key-model"
    assert params.get("openaitts_model") is None
    assert saved["openaitts_tts_model"] == "new-key-model"
    assert "openaitts_model" not in saved


def test_raw_params_read_uses_migrated_key_after_load(tmp_path):
    json_path = tmp_path / "params.json"
    json_path.write_text(
        json.dumps({"xiaomi_ttsmodel": "webui-saved-model"}), encoding="utf-8"
    )

    AppParams(_json_path=json_path.as_posix())

    raw_params = json.loads(json_path.read_text(encoding="utf-8"))
    assert raw_params["xiaomi_tts_model"] == "webui-saved-model"
    assert "xiaomi_ttsmodel" not in raw_params


def test_retired_gemini_model_under_old_key_uses_default(tmp_path):
    json_path = tmp_path / "params.json"
    json_path.write_text(
        json.dumps({"gemini_ttsmodel": RETIRED_GEMINI_TTS_MODELS[0]}),
        encoding="utf-8",
    )

    params = AppParams(_json_path=json_path.as_posix())
    saved = json.loads(json_path.read_text(encoding="utf-8"))
    default_model = AppParams._get_defaults()["gemini_tts_model"]

    assert params.gemini_tts_model == default_model
    assert params.get("gemini_ttsmodel") is None
    assert saved["gemini_tts_model"] == default_model
    assert "gemini_ttsmodel" not in saved


def test_params_without_old_key_are_not_rewritten(monkeypatch, tmp_path):
    json_path = tmp_path / "params.json"
    json_path.write_text(
        json.dumps({"openaitts_tts_model": "current-model"}), encoding="utf-8"
    )
    save_calls = []
    monkeypatch.setattr(AppParams, "_save_to_disk", lambda self: save_calls.append(self))

    params = AppParams(_json_path=json_path.as_posix())

    assert params.openaitts_tts_model == "current-model"
    assert save_calls == []


def test_saved_openai_tts_model_list_key_is_migrated(tmp_path):
    json_path = tmp_path / "cfg.json"
    json_path.write_text(
        json.dumps({"openaitts_model": "custom-model,another-custom-model"}),
        encoding="utf-8",
    )

    settings = AppSettings(_json_path=json_path.as_posix())
    saved = json.loads(json_path.read_text(encoding="utf-8"))

    expected = f"{OPENAITTS_TTS_MODELS},custom-model,another-custom-model"
    assert settings.openaitts_tts_model == expected
    assert settings.get("openaitts_model") is None
    assert saved["openaitts_tts_model"] == expected
    assert "openaitts_model" not in saved


def test_saved_openai_tts_model_lists_are_merged_without_duplicates(tmp_path):
    json_path = tmp_path / "cfg.json"
    json_path.write_text(
        json.dumps(
            {
                "openaitts_model": f"{OPENAITTS_TTS_MODELS},custom-model",
                "openaitts_tts_model": OPENAITTS_TTS_MODELS,
            }
        ),
        encoding="utf-8",
    )

    settings = AppSettings(_json_path=json_path.as_posix())
    saved = json.loads(json_path.read_text(encoding="utf-8"))

    expected = f"{OPENAITTS_TTS_MODELS},custom-model"
    assert settings.openaitts_tts_model == expected
    assert settings.openaitts_tts_model.split(',').count("custom-model") == 1
    assert saved["openaitts_tts_model"] == expected
    assert "openaitts_model" not in saved


def test_default_openai_tts_model_list_is_kept_without_old_key(tmp_path):
    json_path = tmp_path / "cfg.json"
    json_path.write_text(json.dumps({"lang": "en"}), encoding="utf-8")

    settings = AppSettings(_json_path=json_path.as_posix())
    saved = json.loads(json_path.read_text(encoding="utf-8"))

    assert settings.openaitts_tts_model == OPENAITTS_TTS_MODELS
    assert saved["openaitts_tts_model"] == OPENAITTS_TTS_MODELS
    assert "openaitts_model" not in saved
