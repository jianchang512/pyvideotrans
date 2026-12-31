"""The custom FFmpeg parameters of the settings also go into the hardware encoder commands."""
import subprocess
from types import SimpleNamespace

import pytest

from videotrans.configure import config
from videotrans.task._stage_assemble import AssembleMixin
from videotrans.task._stage_prepare import PrepareMixin

from tests.test_vas_silent_video import SRT, ffmpeg, needs_ffmpeg, window  # noqa: F401

# the example the setting gives, -b_ref_mode is an option of NVENC
PARAMS = "-bf 7 -b_ref_mode middle"


class Task(PrepareMixin, AssembleMixin):
    """Only what _split_novoice_byraw reads: an input that is not H.264, so it has to be encoded"""

    def __init__(self, folder):
        self.cfg = SimpleNamespace(name="source.mkv", novoice_mp4=f"{folder}/novoice.mp4", cache_folder=str(folder))
        self.uuid = "custom-params"
        self.is_copy_video = False
        self.video_codec_num = 264
        self.video_info = {}

    def signal(self, **kwargs):
        pass


@pytest.fixture(autouse=True)
def defaults(monkeypatch):
    monkeypatch.setattr(config.app_cfg, "exit_soft", False)
    monkeypatch.setattr(config.app_cfg, "video_codec", "h264_nvenc")
    for key, value in {"force_lib": False, "crf": 23, "preset": "slow", "hw_decode": False, "ffmpeg_cmd": ""}.items():
        monkeypatch.setitem(config.settings, key, value)


@pytest.fixture
def started(monkeypatch):
    """The commands given to Popen, ffmpeg is not started"""
    commands = []

    class Process:
        returncode = 0

        def __init__(self, cmd, **kwargs):
            commands.append(cmd)

        def communicate(self, timeout=None):
            return "", ""

    monkeypatch.setattr(subprocess, "Popen", Process)
    return commands


# without a hardware encoder this step starts libx264 the same way
@pytest.mark.parametrize("encoder", ["h264_nvenc", "libx264"])
def test_video_translation_command(encoder, started, tmp_path, monkeypatch):
    monkeypatch.setattr(config.app_cfg, "video_codec", encoder)
    Task(tmp_path)._split_novoice_byraw()
    monkeypatch.setitem(config.settings, "ffmpeg_cmd", PARAMS)
    Task(tmp_path)._split_novoice_byraw()

    without, with_params = started
    # inserted before the output file, as runffmpeg does
    assert with_params == without[:-1] + PARAMS.split() + without[-1:]


def test_an_input_is_refused_in_these_commands_too(started, tmp_path, monkeypatch):
    monkeypatch.setitem(config.settings, "ffmpeg_cmd", "-i http://example.com/a.mp4")

    with pytest.raises(ValueError):
        Task(tmp_path)._subprocess(["-y", "-i", "in.mp4", "out.mp4"])

    assert started == []


@needs_ffmpeg
def test_merge_tool_burns_the_subtitles_with_the_custom_parameters(window, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(config.app_cfg, "video_codec", "libx264")
    monkeypatch.setitem(config.settings, "ffmpeg_cmd", "-metadata comment=custom-params")
    video = tmp_path / "talk.mp4"
    assert ffmpeg("-f", "lavfi", "-i", "color=c=black:s=320x240:d=3", video.as_posix()).returncode == 0
    srt = tmp_path / "talk.srt"
    srt.write_text(SRT, encoding="utf-8")
    window.ysphb_videoinput.text.return_value = video.as_posix()
    window.ysphb_wavinput.text.return_value = ""
    window.ysphb_srtinput.text.return_value = srt.as_posix()
    window.ysphb_issoft.isChecked.return_value = False
    window.language.currentText.return_value = "English"
    window.ysphb_replace.isChecked.return_value = False
    window.ysphb_maxlen.text.return_value = "16"
    window.audio_process.currentIndex.return_value = 0
    window.remain_hr.isChecked.return_value = False

    window.ysphb_startbtn.clicked.connect.call_args.args[0]()

    [result] = (tmp_path / "out").glob("*.mp4")
    assert b"custom-params" in ffmpeg("-i", result.as_posix()).stderr
