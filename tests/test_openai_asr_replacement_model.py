import json

from videotrans.configure._app_settings import AppSettings
from videotrans.configure._default_params import channel_default_params
from videotrans.configure.constants import OPENAIRECOGNAPI_MODELS
from videotrans.recognition import OPENAI_API, get_model_by_type

EXPECTED_MODELS = {
    "whisper-1",
    "gpt-transcribe",
    "gpt-4o-transcribe",
    "gpt-4o-mini-transcribe",
    "gpt-4o-transcribe-diarize",
}


def test_replacement_model_is_available_without_changing_the_default():
    models = OPENAIRECOGNAPI_MODELS.split(",")

    assert models[0] == "whisper-1"
    assert models.count("gpt-transcribe") == 1
    assert EXPECTED_MODELS.issubset(models)
    assert all(models)
    assert len(models) == len(set(models))


def test_openai_default_is_unchanged_and_replacement_model_is_selectable():
    assert channel_default_params()["openairecognapi_model"] == "whisper-1"
    assert "gpt-transcribe" in get_model_by_type(OPENAI_API)


def test_saved_model_list_merge_adds_replacement_and_keeps_user_model(
    tmp_path, monkeypatch
):
    old_models = (
        "whisper-1,gpt-4o-transcribe,gpt-4o-mini-transcribe,"
        "gpt-4o-transcribe-diarize,my-model"
    )
    saved_path = tmp_path / "cfg.json"
    saved_path.write_text(
        json.dumps({"openairecognapi_model": old_models}), encoding="utf-8"
    )

    monkeypatch.setattr(AppSettings, "_handle_hf_token", lambda self: None)
    settings = AppSettings(_json_path=str(tmp_path / "initial.json"))
    monkeypatch.setattr(settings, "_json_path", str(saved_path))

    merged = settings.parse_init()["openairecognapi_model"].split(",")
    defaults = OPENAIRECOGNAPI_MODELS.split(",")

    assert merged[: len(defaults)] == defaults
    assert "gpt-transcribe" in merged
    assert "my-model" in merged
