import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

from videotrans.configure.config import app_cfg
from videotrans.util import _ffmpeg_hwcodec


def test_missing_ffmpeg_stops_after_first_encoder_probe(monkeypatch):
    run = Mock(side_effect=FileNotFoundError("ffmpeg"))
    fake_torch = SimpleNamespace(
        cuda=SimpleNamespace(is_available=lambda: True),
    )

    monkeypatch.setattr(_ffmpeg_hwcodec.platform, "system", lambda: "Windows")
    monkeypatch.setattr(
        _ffmpeg_hwcodec.subprocess, "CREATE_NO_WINDOW", 0, raising=False
    )
    monkeypatch.setattr(_ffmpeg_hwcodec.subprocess, "run", run)
    monkeypatch.setattr(app_cfg, "codec_cache", {"existing": "libx264"})
    monkeypatch.setitem(sys.modules, "torch", fake_torch)

    assert _ffmpeg_hwcodec.get_video_codec(264, force=True) == "libx264"
    run.assert_called_once()


def test_unsupported_encoder_continues_to_next_candidate(monkeypatch, tmp_path):
    unsupported = subprocess.CalledProcessError(1, ["ffmpeg"])
    run = Mock(
        side_effect=[unsupported, subprocess.CompletedProcess(["ffmpeg"], 0)]
    )
    fake_torch = SimpleNamespace(
        cuda=SimpleNamespace(is_available=lambda: True),
    )
    (tmp_path / "videotrans").mkdir()

    monkeypatch.setattr(_ffmpeg_hwcodec.platform, "system", lambda: "Windows")
    monkeypatch.setattr(
        _ffmpeg_hwcodec.subprocess, "CREATE_NO_WINDOW", 0, raising=False
    )
    monkeypatch.setattr(_ffmpeg_hwcodec.subprocess, "run", run)
    monkeypatch.setattr(_ffmpeg_hwcodec, "ROOT_DIR", tmp_path)
    monkeypatch.setattr(app_cfg, "codec_cache", {"existing": "libx264"})
    monkeypatch.setitem(sys.modules, "torch", fake_torch)

    assert _ffmpeg_hwcodec.get_video_codec(264, force=True) == "h264_qsv"
    assert run.call_count == 2
