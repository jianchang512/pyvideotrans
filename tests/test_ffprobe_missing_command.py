from unittest.mock import Mock

import pytest


def test_missing_ffprobe_names_the_failed_command(monkeypatch):
    from videotrans.configure.excepts import FFmpegError
    from videotrans.util import _ffprobe

    monkeypatch.setattr(
        _ffprobe.subprocess,
        "run",
        Mock(side_effect=FileNotFoundError),
    )

    with pytest.raises(FFmpegError, match=r"Command not found: ffprobe\."):
        _ffprobe._run_ffprobe_internal(["-version"])
