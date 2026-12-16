from urllib.parse import parse_qs, urlsplit
from unittest.mock import Mock

import requests

from videotrans.configure.config import params
from videotrans.translator import _transapi


def test_transapi_preserves_reserved_characters_in_secret(monkeypatch):
    monkeypatch.setitem(params, "transapi_url", "https://example.test/translate")
    monkeypatch.setitem(params, "transapi_key", "key&scope=admin+ops#fragment")
    translator = _transapi.TransAPI(
        text_list=[], source_code="en-US", target_code="zh-CN"
    )
    requested = {}

    def fake_get(url, **kwargs):
        requested["url"] = requests.Request(
            "GET", url, params=kwargs.get("params")
        ).prepare().url
        response = Mock()
        response.json.return_value = {"code": 0, "text": "translated"}
        return response

    monkeypatch.setattr(_transapi.requests, "get", fake_get)

    assert translator._item_task("hello/world") == "translated"
    assert parse_qs(urlsplit(requested["url"]).query) == {
        "target_language": ["zh-CN"],
        "source_language": ["en"],
        "text": ["hello/world"],
        "secret": ["key&scope=admin+ops#fragment"],
    }
