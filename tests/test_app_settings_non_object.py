import pytest

from videotrans.configure._app_settings import AppSettings


@pytest.mark.parametrize("original", ["[]", "[1, 2]", "1", '"text"', "null", "true"])
def test_non_object_cfg_json_uses_defaults_without_rewriting(tmp_path, original):
    json_path = tmp_path / "cfg.json"
    json_path.write_text(original, encoding="utf-8")
    assert json_path.exists()

    settings = AppSettings(_json_path=json_path.as_posix())

    malformed_path = tmp_path / "malformed.json"
    malformed_path.write_text("{", encoding="utf-8")
    assert settings.to_dict() == AppSettings(
        _json_path=malformed_path.as_posix()
    ).to_dict()
    assert settings.to_dict() == settings._get_defaults()
    assert json_path.read_text(encoding="utf-8") == original


def test_object_cfg_json_still_loads_values(tmp_path):
    json_path = tmp_path / "cfg.json"
    json_path.write_text('{"lang": "en"}', encoding="utf-8")
    assert json_path.exists()

    settings = AppSettings(_json_path=json_path.as_posix())

    assert settings.lang == "en"
