from unittest.mock import Mock

import pytest

from videotrans.configure.config import params, settings
from videotrans.task.taskcfg import SrtItem
from videotrans.translator import LIBRE_INDEX, _base, _libre, run


@pytest.mark.parametrize("target", ["en", "de"])
def test_libre_preserves_translated_subtitle_casing(monkeypatch, tmp_path, target):
    lines = ["NASA", "Open case/FileID"]
    response = Mock()
    response.json.return_value = {"translatedText": "[0] NASA\n[1] Open case/FileID"}
    monkeypatch.setattr(_libre.requests, "post", lambda **kwargs: response)
    monkeypatch.setattr(params, "libre_api", "http://localhost:5000")
    monkeypatch.setattr(_base, "TEMP_ROOT", tmp_path.as_posix())
    monkeypatch.setattr(settings, "trans_thread", 2)
    monkeypatch.setattr(_base.BaseTrans, "signal", lambda self, **kwargs: None)
    items = [SrtItem(line=i + 1, text=t) for i, t in enumerate(["uno", "dos"])]

    result = run(translate_type=LIBRE_INDEX, text_list=items, source_code="es", target_code=target)

    assert [item.text for item in result] == lines
