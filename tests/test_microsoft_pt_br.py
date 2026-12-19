from urllib.parse import parse_qs, urlparse

import pytest

from videotrans.translator import (
    MICROSOFT_INDEX,
    _microsoft,
    get_source_target_code,
)
from videotrans.translator._microsoft import Microsoft


@pytest.mark.parametrize(
    ("app_target", "expected"),
    [
        ("pt-br", "pt-br"),
        ("pt", "pt"),
    ],
)
def test_microsoft_language_code_resolution(app_target, expected):
    _, target_code = get_source_target_code(
        show_source="auto",
        show_target=app_target,
        translate_type=MICROSOFT_INDEX,
    )

    assert target_code == expected


@pytest.mark.parametrize(
    ("app_target", "expected"),
    [
        ("pt-br", "pt"),
        ("pt", "pt-PT"),
        ("zh-cn", "zh-Hans"),
    ],
)
def test_microsoft_request_target(monkeypatch, app_target, expected):
    requested_urls = []

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return [{"translations": [{"text": "translated"}]}]

    def fake_post(url, **kwargs):
        requested_urls.append(url)
        return FakeResponse()

    monkeypatch.setattr(_microsoft.requests, "post", fake_post)
    _, target_code = get_source_target_code(
        show_source="auto",
        show_target=app_target,
        translate_type=MICROSOFT_INDEX,
    )

    result = Microsoft(source_code="auto", target_code=target_code)._item_task("hello")

    assert result == "translated"
    assert parse_qs(urlparse(requested_urls[0]).query)["to"] == [expected]
