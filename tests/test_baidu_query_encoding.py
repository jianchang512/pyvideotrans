import importlib.util
import sys
from pathlib import Path
from unittest.mock import MagicMock
from urllib.parse import parse_qs, urlsplit

import pytest
import requests


@pytest.fixture
def baidu(monkeypatch):
    tenacity = MagicMock()
    tenacity.retry = lambda *args, **kwargs: (lambda func: func)
    monkeypatch.setitem(sys.modules, "tenacity", tenacity)
    for name in (
        "videotrans.configure.config",
        "videotrans.configure.excepts",
        "videotrans.util._srt_parse",
    ):
        monkeypatch.setitem(sys.modules, name, MagicMock())
    base = MagicMock()
    base.BaseTrans = type("BaseTrans", (), {})
    monkeypatch.setitem(sys.modules, "videotrans.translator._base", base)

    path = Path(__file__).resolve().parents[1] / "videotrans/translator/_baidu.py"
    spec = importlib.util.spec_from_file_location("baidu_under_test", path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    module.params = {"baidu_appid": "appid", "baidu_key": "key"}
    module.cleartext = lambda text: text
    return module


@pytest.mark.parametrize("text", ["Tom & Jerry", "C++ #1", "50% off\nnext line"])
def test_query_text_reaches_baidu_unchanged(baidu, monkeypatch, text):
    sent = {}

    def fake_get(url, params=None, **kwargs):
        # build the URL the same way requests does before sending it
        prepared = requests.Request("GET", url, params=params).prepare()
        sent.update(parse_qs(urlsplit(prepared.url).query))
        response = MagicMock()
        response.json.return_value = {"trans_result": [{"dst": "ok"}]}
        return response

    monkeypatch.setattr(baidu.requests, "get", fake_get)
    translator = baidu.Baidu.__new__(baidu.Baidu)
    translator.target_code = "zh"
    translator._exit = lambda: False

    assert translator._item_task(text) == "ok"
    assert sent["q"] == [text]
    assert sent["to"] == ["zh"]
    assert sent["appid"] == ["appid"]
