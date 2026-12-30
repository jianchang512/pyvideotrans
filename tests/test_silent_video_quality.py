import shutil
import subprocess
from types import SimpleNamespace

import pytest

from videotrans.configure import config
from videotrans.task import _stage_assemble
from videotrans.task._stage_assemble import AssembleMixin
from videotrans.task._stage_prepare import PrepareMixin

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not found")


class Task(PrepareMixin, AssembleMixin):
    """Only what _split_novoice_byraw reads: an input that is not H.264, so it has to be encoded"""

    def __init__(self, source, folder):
        self.cfg = SimpleNamespace(name=str(source), novoice_mp4=f"{folder}/novoice.mp4", cache_folder=str(folder))
        self.uuid = "silent-video"
        self.is_copy_video = False
        self.video_codec_num = 264
        self.video_info = {}

    def signal(self, **kwargs):
        pass


@pytest.fixture(autouse=True)
def defaults(monkeypatch):
    monkeypatch.setattr(config.app_cfg, "exit_soft", False)
    monkeypatch.setattr(config.app_cfg, "video_codec", "libx264")
    for key, value in {"force_lib": False, "crf": 23, "preset": "slow", "hw_decode": False, "ffmpeg_cmd": ""}.items():
        monkeypatch.setitem(config.settings, key, value)


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "source.avi"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25:duration=1",
                    "-c:v", "mpeg4", str(path)], check=True)
    return path


def x264_quality(folder):
    """libx264 writes its settings into the stream"""
    return (folder / "novoice.mp4").read_bytes().split(b" crf=")[1].split()[0]


@needs_ffmpeg
def test_without_hardware_encoder(source, tmp_path):
    Task(source, tmp_path)._split_novoice_byraw()

    assert x264_quality(tmp_path) == b"18.0"


@needs_ffmpeg
def test_fallback_after_hardware_error(source, tmp_path, monkeypatch):
    monkeypatch.setattr(config.app_cfg, "video_codec", "h264_nvenc")
    task = Task(source, tmp_path)
    monkeypatch.setattr(task, "_subprocess", lambda cmd: (_ for _ in ()).throw(RuntimeError("no NVENC")))

    task._split_novoice_byraw()

    assert x264_quality(tmp_path) == b"18.0"


@pytest.mark.parametrize(("encoder", "option", "value"), [
    ("h264_nvenc", "-cq", "18"),
    ("h264_videotoolbox", "-q:v", "74"),
    ("h264_qsv", "-global_quality", "18"),
    ("h264_amf", "-qp_i", "18"),
])
def test_hardware_encoder(encoder, option, value, tmp_path, monkeypatch):
    monkeypatch.setattr(config.app_cfg, "video_codec", encoder)
    monkeypatch.setattr(_stage_assemble.platform, "system", lambda: "Windows")
    task, commands = Task("source.mkv", tmp_path), []
    monkeypatch.setattr(task, "_subprocess", commands.append)

    task._split_novoice_byraw()

    [cmd] = commands
    assert cmd[cmd.index("-c:v") + 1] == encoder
    assert option in cmd and cmd[cmd.index(option) + 1] == value
    assert cmd[-1] == "novoice.mp4"
