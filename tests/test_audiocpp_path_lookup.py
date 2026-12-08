import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from videotrans.util import help_audiocpp


@pytest.mark.parametrize("system", ["Darwin", "Linux"])
@pytest.mark.parametrize("name", ["cli", "server"])
def test_get_audiobin_uses_path_installation(monkeypatch, system, name):
    monkeypatch.setattr(help_audiocpp, "_os", system)
    monkeypatch.setattr(help_audiocpp.Path, "exists", lambda self: False)
    monkeypatch.setattr(
        help_audiocpp.shutil, "which", lambda command: f"/usr/local/bin/{command}"
    )

    assert help_audiocpp.get_audiobin(name) == f"audiocpp_{name}"


def test_linux_download_check_and_lookup_agree_on_path_installation(monkeypatch):
    monkeypatch.setattr(help_audiocpp, "_os", "Linux")
    monkeypatch.setattr(help_audiocpp.Path, "exists", lambda self: False)
    monkeypatch.setattr(
        help_audiocpp.shutil, "which", lambda command: f"/usr/local/bin/{command}"
    )
    download = Mock(side_effect=AssertionError("must not download a PATH installation"))
    monkeypatch.setitem(
        sys.modules, "videotrans.util.help_down", SimpleNamespace(down_zip=download)
    )

    help_audiocpp.download_audiocpp_check()

    assert help_audiocpp.get_audiobin("server") == "audiocpp_server"
    download.assert_not_called()


@pytest.mark.parametrize("system", ["Linux", "Windows"])
@pytest.mark.parametrize("missing", ["audiocpp_cli", "audiocpp_server"])
def test_get_audiobin_requires_both_path_commands(monkeypatch, system, missing):
    monkeypatch.setattr(help_audiocpp, "_os", system)
    monkeypatch.setattr(help_audiocpp.Path, "exists", lambda self: False)
    monkeypatch.setattr(
        help_audiocpp.shutil,
        "which",
        lambda command: None if command == missing else f"/usr/local/bin/{command}",
    )

    with pytest.raises(FileNotFoundError):
        help_audiocpp.get_audiobin("server")


@pytest.mark.parametrize("system", ["Darwin", "Linux", "Windows"])
def test_get_audiobin_prefers_bundled_binary(monkeypatch, system):
    monkeypatch.setattr(help_audiocpp, "_os", system)
    monkeypatch.setattr(help_audiocpp.Path, "exists", lambda self: True)
    which = Mock(side_effect=AssertionError("must not look up PATH"))
    monkeypatch.setattr(help_audiocpp.shutil, "which", which)

    expected = f"{help_audiocpp.ROOT_DIR}/audio_cpp/audiocpp_server"
    if system == "Windows":
        expected += ".exe"
    assert help_audiocpp.get_audiobin("server") == expected
    which.assert_not_called()
