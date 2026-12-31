from urllib.parse import parse_qs, urlparse

import pytest

from videotrans.translator import (
    GOOGLE_INDEX,
    MICROSOFT_INDEX,
    _microsoft,
    _runner,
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
    ("app_source", "app_target", "expected_source", "expected_target"),
    [
        ("auto", "pt-br", "auto", "pt"),
        ("pt-br", "fil", "pt-br", "fil"),
        ("fil", "mn", "fil", "mn-Mong"),
        ("mn", "pt", "mn-Mong", "pt-PT"),
        ("auto", "zh-cn", "auto", "zh-Hans"),
    ],
)
def test_google_fallback_matches_direct_microsoft(
    monkeypatch, app_source, app_target, expected_source, expected_target
):
    requested_params = []
    resolved_codes = []

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return [{"translations": [{"text": "translated"}]}]

    def fake_post(url, **kwargs):
        requested_params.append(parse_qs(urlparse(url).query, keep_blank_values=True))
        return FakeResponse()

    def run_microsoft(self):
        resolved_codes.append((self.source_code, self.common_target_code))
        return self._item_task("hello")

    monkeypatch.setattr(_runner, "_check_gorm", lambda **kwargs: 503)
    monkeypatch.setattr(_microsoft.requests, "post", fake_post)
    monkeypatch.setattr(Microsoft, "run", run_microsoft)

    for translate_type in (MICROSOFT_INDEX, GOOGLE_INDEX):
        assert _runner.run(
            translate_type=translate_type,
            source_code=app_source,
            target_code=app_target,
        ) == "translated"

    assert requested_params[0]["to"] == [expected_target]
    assert requested_params[0] == requested_params[1]
    assert resolved_codes == [(expected_source, app_target)] * 2


def test_successful_google_probe_keeps_google_codes(monkeypatch):
    from videotrans.translator._google import Google

    monkeypatch.setattr(_runner, "_check_gorm", lambda **kwargs: 200)
    monkeypatch.setattr(
        Google, "run", lambda self: (self.source_code, self.target_code, self.common_target_code)
    )

    assert _runner.run(
        translate_type=GOOGLE_INDEX, source_code="fil", target_code="pt-br"
    ) == ("tl", "pt", "pt-br")
