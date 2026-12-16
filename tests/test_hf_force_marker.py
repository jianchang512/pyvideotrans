import os
from unittest.mock import Mock

import requests

from videotrans.util import help_misc


def test_marker_replaces_mirror_endpoint(tmp_path, monkeypatch):
    marker = tmp_path / "huggingface.txt"
    marker.touch()
    assert marker.exists()
    monkeypatch.setattr(help_misc, "ROOT_DIR", str(tmp_path))
    monkeypatch.setenv("HF_ENDPOINT", "https://hf-mirror.com")
    head = Mock(side_effect=AssertionError("network called"))
    monkeypatch.setattr(requests, "head", head)

    assert help_misc.is_connect_hf() is True
    assert os.environ["HF_ENDPOINT"] == "https://huggingface.co"
    head.assert_not_called()


def test_marker_sets_missing_endpoint(tmp_path, monkeypatch):
    marker = tmp_path / "huggingface.txt"
    marker.touch()
    assert marker.exists()
    monkeypatch.setattr(help_misc, "ROOT_DIR", str(tmp_path))
    monkeypatch.delenv("HF_ENDPOINT", raising=False)
    head = Mock(side_effect=AssertionError("network called"))
    monkeypatch.setattr(requests, "head", head)

    assert help_misc.is_connect_hf() is True
    assert os.environ["HF_ENDPOINT"] == "https://huggingface.co"
    head.assert_not_called()


def test_failed_connection_uses_mirror(tmp_path, monkeypatch):
    monkeypatch.setattr(help_misc, "ROOT_DIR", str(tmp_path))
    monkeypatch.delenv("HF_ENDPOINT", raising=False)
    monkeypatch.setattr(requests, "head", Mock(side_effect=RuntimeError("offline")))

    assert help_misc.is_connect_hf() is False
    assert os.environ["HF_ENDPOINT"] == "https://hf-mirror.com"


def test_successful_connection_uses_huggingface(tmp_path, monkeypatch):
    monkeypatch.setattr(help_misc, "ROOT_DIR", str(tmp_path))
    monkeypatch.delenv("HF_ENDPOINT", raising=False)
    monkeypatch.setattr(requests, "head", Mock())

    assert help_misc.is_connect_hf() is True
    assert os.environ["HF_ENDPOINT"] == "https://huggingface.co"
