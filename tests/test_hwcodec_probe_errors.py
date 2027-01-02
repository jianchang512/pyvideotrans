import json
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


def test_force_recheck_replaces_stale_cached_encoder_when_all_hw_fail(
    monkeypatch, tmp_path
):
    unsupported = subprocess.CalledProcessError(1, ["ffmpeg"])
    run = Mock(side_effect=[unsupported, unsupported, unsupported])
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
    monkeypatch.setattr(app_cfg, "codec_cache", {"Windows-264": "h264_nvenc"})
    monkeypatch.setitem(sys.modules, "torch", fake_torch)

    assert _ffmpeg_hwcodec.get_video_codec(264, force=True) == "libx264"
    assert run.call_count == 3
    assert app_cfg.codec_cache["Windows-264"] == "libx264"
    saved = json.loads(
        (tmp_path / "videotrans" / "codec.json").read_text(encoding="utf-8")
    )
    assert saved["Windows-264"] == "libx264"


def test_uncached_codec_key_persists_software_fallback_when_other_key_cached(
    monkeypatch, tmp_path
):
    unsupported = subprocess.CalledProcessError(1, ["ffmpeg"])
    run = Mock(side_effect=[unsupported, unsupported, unsupported])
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
    monkeypatch.setattr(app_cfg, "codec_cache", {"Windows-264": "libx264"})
    monkeypatch.setitem(sys.modules, "torch", fake_torch)

    assert _ffmpeg_hwcodec.get_video_codec(265, force=False) == "libx265"
    assert run.call_count == 3
    saved = json.loads(
        (tmp_path / "videotrans" / "codec.json").read_text(encoding="utf-8")
    )
    assert saved == {"Windows-264": "libx264", "Windows-265": "libx265"}
