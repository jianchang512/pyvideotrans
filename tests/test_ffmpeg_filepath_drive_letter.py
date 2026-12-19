import subprocess
from unittest.mock import Mock

import pytest


@pytest.mark.parametrize(
    "cmd",
    [
        ["ffmpeg", "-i", "C:/Users/a/in.mp4", "output.mp4"],
        ["ffmpeg", "-i", r"D:\x\in.mp4", "output.mp4"],
        ["ffmpeg", "-i", "c:/users/a/in.mp4", "output.mp4"],
        ["ffmpeg", "-i", "input.mp4", "D:/x/out.mp4"],
        ["ffmpeg", "-i", "input.mp4", r"E:\x\out.mp4"],
    ],
)
def test_drive_letter_is_not_a_special_character(cmd):
    from videotrans.util.help_ffmpeg import get_filepath_from_cmd

    assert get_filepath_from_cmd(cmd) is None


@pytest.mark.parametrize(
    "path",
    [
        "C:/a:b.mp4",
        "C:/x/te?st.mp4",
        "C:/x/a|b.mp4",
        "a:b.mp4",
    ],
)
def test_other_special_characters_are_rejected(path):
    from videotrans.util.help_ffmpeg import get_filepath_from_cmd

    assert get_filepath_from_cmd(["ffmpeg", "-i", path, "output.mp4"]) is not None


def test_long_drive_path_is_rejected():
    from videotrans.util.help_ffmpeg import get_filepath_from_cmd

    path = "C:/" + "a" * 300

    assert get_filepath_from_cmd(["ffmpeg", "-i", path, "output.mp4"]) is not None


def test_runffmpeg_shows_special_character_hint_on_windows(monkeypatch):
    from videotrans.configure.excepts import FFmpegError
    from videotrans.util import _ffmpeg_runner

    error = subprocess.CalledProcessError(
        1,
        ["ffmpeg"],
        stderr="C:/x/te?st.mp4: No such file or directory",
    )
    monkeypatch.setattr(_ffmpeg_runner, "_os", "Windows")
    monkeypatch.setattr(_ffmpeg_runner.subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    monkeypatch.setattr(_ffmpeg_runner.subprocess, "run", Mock(side_effect=error))

    with pytest.raises(FFmpegError, match="special characters"):
        _ffmpeg_runner.runffmpeg(["-i", "C:/x/te?st.mp4", "output.mp4"])


def test_runffmpeg_keeps_concise_error_for_clean_drive_path(monkeypatch):
    from videotrans.configure.excepts import FFmpegError
    from videotrans.util import _ffmpeg_runner

    error_message = "C:/x/in.mp4: No such file or directory"
    error = subprocess.CalledProcessError(
        1,
        ["ffmpeg"],
        stderr=error_message,
    )
    path_diagnostic = Mock(wraps=_ffmpeg_runner.get_filepath_from_cmd)
    monkeypatch.setattr(_ffmpeg_runner, "_os", "Windows")
    monkeypatch.setattr(_ffmpeg_runner.subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    monkeypatch.setattr(_ffmpeg_runner.subprocess, "run", Mock(side_effect=error))
    monkeypatch.setattr(_ffmpeg_runner, "get_filepath_from_cmd", path_diagnostic)

    with pytest.raises(FFmpegError) as exc_info:
        _ffmpeg_runner.runffmpeg(["-i", "C:/x/in.mp4", "output.mp4"])

    assert str(exc_info.value) == error_message
    assert "special characters" not in str(exc_info.value)
    path_diagnostic.assert_called_once()
