import shutil
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest
from PySide6 import QtCore

from videotrans import winform
from videotrans.configure import config
from videotrans.util import _ffmpeg_hwcodec, _ffprobe, help_misc
from videotrans.winform import fn_vas

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not found")


def test_the_probe_frame_is_big_enough_for_hardware_encoders(monkeypatch, tmp_path):
    run = Mock(return_value=subprocess.CompletedProcess(["ffmpeg"], 0))
    (tmp_path / "videotrans").mkdir()
    monkeypatch.setattr(_ffmpeg_hwcodec.platform, "system", lambda: "Windows")
    monkeypatch.setattr(_ffmpeg_hwcodec.subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    monkeypatch.setattr(_ffmpeg_hwcodec.subprocess, "run", run)
    monkeypatch.setattr(_ffmpeg_hwcodec, "ROOT_DIR", tmp_path)
    monkeypatch.setattr(config.app_cfg, "codec_cache", {})
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: True)))

    _ffmpeg_hwcodec.get_video_codec(264, force=True)

    command = run.call_args.args[0]
    source = command[command.index("-i") + 1]
    width, height = map(int, source.split("size=")[1].split(":")[0].split("x"))
    # NVENC H.264 needs at least 145x49, H.265 on AMD VCN 5 at least 384x128
    assert width >= 384 and height >= 128


class Thread:
    """Stands in for QThread: start() runs the merge at once"""

    def __init__(self, parent=None):
        pass

    def start(self):
        self.run()


class Signal:
    """Stands in for Signal: emit() passes the message to the window's feed()"""

    def __init__(self, *types):
        self.slots = []

    def connect(self, slot):
        self.slots.append(slot)

    def emit(self, text):
        for slot in self.slots:
            slot(text)


@needs_ffmpeg
@pytest.mark.parametrize(("force_lib", "encoders"), [
    pytest.param(False, ["h264_nvenc", "libx264"], id="hardware-encoder-refuses-the-video"),
    pytest.param(True, ["libx264"], id="software-forced"),
])
def test_merge_tool_burns_subtitles_with_the_software_encoder(force_lib, encoders, monkeypatch, tmp_path):
    video = tmp_path / "talk.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=320x240:d=1", str(video)],
                   check=True)
    srt = tmp_path / "talk.srt"
    srt.write_text("1\n00:00:00,100 --> 00:00:00,900\nHello\n", encoding="utf-8")
    out, temp = tmp_path / "out", tmp_path / "tmp"
    out.mkdir()
    temp.mkdir()

    # the window, whose widgets hold what the user chose
    win = MagicMock()
    win.output_data.text.return_value = out.as_posix()
    win.ysphb_videoinput.text.return_value = video.as_posix()
    win.ysphb_wavinput.text.return_value = ""
    win.ysphb_srtinput.text.return_value = srt.as_posix()
    win.ysphb_issoft.isChecked.return_value = False
    win.language.currentText.return_value = "English"
    win.ysphb_maxlen.text.return_value = "16"
    win.audio_process.currentIndex.return_value = 0
    win.remain_hr.isChecked.return_value = False

    errors = []
    monkeypatch.setattr(help_misc, "show_error", errors.append)
    monkeypatch.setattr(winform, "get_cls", lambda name: lambda: win)
    monkeypatch.setattr(QtCore, "QThread", Thread)
    monkeypatch.setattr(QtCore, "Signal", Signal)
    monkeypatch.setattr(config, "TEMP_DIR", temp.as_posix())
    monkeypatch.setattr(_ffprobe, "get_video_info", lambda file: {"streams_audio": 0})
    monkeypatch.setattr(_ffprobe, "get_video_duration", lambda file: 1000)
    monkeypatch.setattr(config.app_cfg, "video_codec", "h264_nvenc")
    for key, value in {"force_lib": force_lib, "hw_decode": True, "crf": 23, "preset": "slow"}.items():
        monkeypatch.setitem(config.settings, key, value)

    commands, real_popen = [], subprocess.Popen

    def popen(cmd, *args, **kwargs):
        if "h264_nvenc" in cmd:
            commands.append(cmd)
            # fails like an encoder that refuses the video, with or without a GPU
            cmd = [part if part != "h264_nvenc" else "no_such_encoder" for part in cmd]
        elif "libx264" in cmd:
            commands.append(cmd)
        return real_popen(cmd, *args, **kwargs)

    monkeypatch.setattr(subprocess, "Popen", popen)
    fn_vas.openwin()

    win.ysphb_startbtn.clicked.connect.call_args.args[0]()

    assert errors == []
    assert [cmd[cmd.index("-c:v") + 1] for cmd in commands] == encoders
    assert "-hwaccel" not in commands[-1]
    assert len(list(out.glob("*.mp4"))) == 1
