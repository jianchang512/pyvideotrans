import json

import pytest

from videotrans.configure._app_settings import AppSettings
from videotrans.recognition import _openairecognapi


@pytest.mark.parametrize("hotwords", ["007", "3.10", "True", "false", "2026"])
def test_single_hotword_is_not_changed_by_reloading(tmp_path, monkeypatch, hotwords):
    json_path = tmp_path / "cfg.json"
    json_path.write_text(json.dumps({"hotwords": hotwords}), encoding="utf-8")

    # 每次加载都会写回文件，第二次读取的是写回后的值
    AppSettings(_json_path=json_path.as_posix())
    settings = AppSettings(_json_path=json_path.as_posix())

    assert settings.get("hotwords") == hotwords
    monkeypatch.setattr(_openairecognapi, "settings", settings)
    assert _openairecognapi._extra_kwargs("auto") == {"keywords": [hotwords]}


def test_other_numeric_text_still_loads_as_number(tmp_path):
    json_path = tmp_path / "cfg.json"
    json_path.write_text(json.dumps({"crf": "18"}), encoding="utf-8")

    settings = AppSettings(_json_path=json_path.as_posix())

    assert settings.crf == 18
    assert type(settings.crf) is int
