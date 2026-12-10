import json

import pytest

from videotrans.configure._app_params import AppParams


@pytest.mark.parametrize(
    "saved_value", [[], [1], "text", "", 7, -3, 1.5, True, False, None]
)
def test_non_object_params_json_uses_defaults_without_rewriting(tmp_path, saved_value):
    json_path = tmp_path / "params.json"
    original = json.dumps(saved_value)
    json_path.write_text(original, encoding="utf-8")

    params = AppParams(_json_path=json_path.as_posix())

    defaults = AppParams._get_defaults()
    assert params.is_cuda == defaults["is_cuda"]
    assert params.get("f5tts_role") == defaults["f5tts_role"]
    assert json_path.read_text(encoding="utf-8") == original
