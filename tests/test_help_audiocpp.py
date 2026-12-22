from pathlib import Path
from unittest.mock import patch

import pytest

from videotrans.util import help_audiocpp


def _path_binaries(binary):
    return f"/usr/local/bin/{binary}"


def test_get_audiobin_uses_linux_path_fallback(tmp_path):
    with (
        patch.object(help_audiocpp, "ROOT_DIR", str(tmp_path)),
        patch.object(help_audiocpp, "_os", "Linux"),
        patch.object(help_audiocpp.shutil, "which", side_effect=_path_binaries) as which,
    ):
        assert help_audiocpp.get_audiobin("server") == "audiocpp_server"

    assert [call.args[0] for call in which.call_args_list] == [
        "audiocpp_cli",
        "audiocpp_server",
    ]


def test_get_audiobin_uses_macos_path_fallback(tmp_path):
    with (
        patch.object(help_audiocpp, "ROOT_DIR", str(tmp_path)),
        patch.object(help_audiocpp, "_os", "Darwin"),
        patch.object(help_audiocpp.shutil, "which", side_effect=_path_binaries),
    ):
        assert help_audiocpp.get_audiobin("cli") == "audiocpp_cli"


def test_get_audiobin_prefers_local_binary(tmp_path):
    local_binary = tmp_path / "audio_cpp" / "audiocpp_server"
    local_binary.parent.mkdir()
    local_binary.touch()

    with (
        patch.object(help_audiocpp, "ROOT_DIR", str(tmp_path)),
        patch.object(help_audiocpp, "_os", "Linux"),
        patch.object(help_audiocpp.shutil, "which") as which,
    ):
        assert help_audiocpp.get_audiobin("server") == str(local_binary)

    which.assert_not_called()


def test_get_audiobin_raises_when_binary_is_missing(tmp_path):
    expected_binary = Path(tmp_path, "audio_cpp", "audiocpp_server")

    with (
        patch.object(help_audiocpp, "ROOT_DIR", str(tmp_path)),
        patch.object(help_audiocpp, "_os", "Linux"),
        patch.object(help_audiocpp.shutil, "which", return_value=None),
        pytest.raises(FileNotFoundError, match=f"No File: {expected_binary}"),
    ):
        help_audiocpp.get_audiobin("server")
