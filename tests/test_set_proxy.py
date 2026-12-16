import os

import pytest

from videotrans.util import help_misc


@pytest.mark.parametrize(
    "value,expected",
    [
        ("http://Alice:PaSsWORD@proxy.example:8080", "http://Alice:PaSsWORD@proxy.example:8080"),
        ("HTTPS://Alice:PaSsWORD@proxy.example:8080", "HTTPS://Alice:PaSsWORD@proxy.example:8080"),
        ("SOCKS5://Alice:PaSsWORD@proxy.example:8080", "SOCKS5://Alice:PaSsWORD@proxy.example:8080"),
        ("Alice:PaSsWORD@proxy.example:8080", "http://Alice:PaSsWORD@proxy.example:8080"),
    ],
)
@pytest.mark.parametrize("source", ["setter", "HTTP_PROXY", "HTTPS_PROXY"])
def test_set_proxy_preserves_case(monkeypatch, value, expected, source):
    monkeypatch.setattr(help_misc.app_cfg, "proxy", "")
    monkeypatch.setenv("HTTP_PROXY", "")
    monkeypatch.setenv("HTTPS_PROXY", "")

    if source == "setter":
        assert help_misc.set_proxy(value) == expected
        assert help_misc.app_cfg.proxy == expected
        assert os.environ["HTTP_PROXY"] == expected
        assert os.environ["HTTPS_PROXY"] == expected
    else:
        monkeypatch.setenv(source, value)
        assert help_misc.set_proxy() == expected


def test_delete_proxy_clears_lowercase_environment(monkeypatch):
    monkeypatch.setattr(help_misc.app_cfg, "proxy", "http://configured.example:8080")
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
        monkeypatch.setenv(key, "http://environment.example:8080")

    help_misc.set_proxy("del")

    assert help_misc.app_cfg.proxy == ""
    assert not {
        "HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"
    }.intersection(os.environ)
