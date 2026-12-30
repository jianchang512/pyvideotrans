import shutil
import subprocess
from types import SimpleNamespace

import pytest

from videotrans.configure import config
from videotrans.task._stage_assemble import AssembleMixin
from videotrans.task._stage_prepare import PrepareMixin

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not found")

CROP = "crop=trunc(iw/2)*2:trunc(ih/2)*2:0:0"


class Task(PrepareMixin, AssembleMixin):
    """Only what _split_novoice_byraw reads"""

    def __init__(self, source, folder, width, height, is_copy_video=False):
        self.cfg = SimpleNamespace(name=str(source), novoice_mp4=f"{folder}/novoice.mp4", cache_folder=str(folder))
        self.uuid = "odd-size"
        self.is_copy_video = is_copy_video
        self.video_codec_num = 264
        self.video_info = {"width": width, "height": height}

    def signal(self, **kwargs):
        pass


@pytest.fixture(autouse=True)
def defaults(monkeypatch):
    monkeypatch.setattr(config.app_cfg, "exit_soft", False)
    monkeypatch.setattr(config.app_cfg, "video_codec", "libx264")
    for key, value in {"force_lib": False, "crf": 23, "preset": "slow", "hw_decode": False, "ffmpeg_cmd": ""}.items():
        monkeypatch.setitem(config.settings, key, value)


def make_video(folder, width, height):
    path = folder / "source.avi"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=640x480:rate=25:duration=1",
                    "-vf", f"format=rgb24,crop={width}:{height}:0:0:exact=1,format=yuv420p",
                    "-c:v", "mpeg4", str(path)], check=True)
    return path


def video_size(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height",
                          "-of", "csv=p=0", str(path)], check=True, capture_output=True, text=True).stdout
    return tuple(int(x) for x in out.strip().split(",")[:2])


@needs_ffmpeg
@pytest.mark.parametrize("force_lib", [False, True])
@pytest.mark.parametrize(("size", "expected"), [
    ((321, 240), (320, 240)),
    ((320, 241), (320, 240)),
    ((321, 241), (320, 240)),
    ((320, 240), (320, 240)),
])
def test_libx264_gets_an_even_size(size, expected, force_lib, tmp_path, monkeypatch):
    monkeypatch.setitem(config.settings, "force_lib", force_lib)

    Task(make_video(tmp_path, *size), tmp_path, *size)._split_novoice_byraw()

    assert video_size(tmp_path / "novoice.mp4") == expected


@needs_ffmpeg
def test_fallback_after_hardware_error(tmp_path, monkeypatch):
    monkeypatch.setattr(config.app_cfg, "video_codec", "h264_nvenc")
    task = Task(make_video(tmp_path, 321, 241), tmp_path, 321, 241)
    monkeypatch.setattr(task, "_subprocess", lambda cmd: (_ for _ in ()).throw(RuntimeError("no NVENC")))

    task._split_novoice_byraw()

    assert video_size(tmp_path / "novoice.mp4") == (320, 240)


@pytest.mark.parametrize(("width", "height", "cropped"), [(1279, 720, True), (1280, 719, True), (1280, 720, False)])
def test_hardware_encoder(width, height, cropped, tmp_path, monkeypatch):
    # NVENC accepts an odd size, but the later libx264 steps cannot read it back
    monkeypatch.setattr(config.app_cfg, "video_codec", "h264_nvenc")
    task, commands = Task("source.webm", tmp_path, width, height), []
    monkeypatch.setattr(task, "_subprocess", commands.append)

    task._split_novoice_byraw()

    [cmd] = commands
    assert (CROP in cmd) is cropped
    assert ("-vf" in cmd) is cropped


def test_copied_stream_is_not_filtered(tmp_path, monkeypatch):
    commands = []
    monkeypatch.setattr("videotrans.task._stage_prepare.runffmpeg", lambda cmd, **kwargs: commands.append(cmd))

    Task("source.mp4", tmp_path, 1279, 719, is_copy_video=True)._split_novoice_byraw()

    [cmd] = commands
    assert cmd[cmd.index("-c:v") + 1] == "copy"
    assert "-vf" not in cmd
