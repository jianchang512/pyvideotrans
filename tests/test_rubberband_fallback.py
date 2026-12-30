"""Changing the speed of audio must still work when pyrubberband can't do it."""

import multiprocessing
import shutil
import sys
import types

import pytest

# conftest.py 在未安装 pydub 时放入的是 mock，其中没有该子模块
pytest.importorskip("pydub.generators")
pytest.importorskip("soundfile")
np = pytest.importorskip("numpy")

from pydub import AudioSegment
from pydub.generators import Sine

from videotrans.task._stage_audio import AudioMixin
from videotrans.util import _ffmpeg_audio

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg and ffprobe are required"
)

SOURCE_MS = 4000


def _use_pyrubberband(monkeypatch, time_stretch):
    module = types.ModuleType("pyrubberband")
    module.time_stretch = time_stretch
    monkeypatch.setitem(sys.modules, "pyrubberband", module)


def _program_missing(y, sr, rate):
    # pyrubberband 找不到 rubberband 程序时抛出的异常
    raise RuntimeError("Failed to execute rubberband. Please verify that rubberband-cli is installed.")


def _half_length(y, sr, rate):
    return y[: len(y) // 2]


def _tone(path, ms=SOURCE_MS):
    audio = Sine(440, sample_rate=48000).to_audio_segment(duration=ms).set_channels(2)
    audio.export(path.as_posix(), format={"m4a": "ipod"}.get(path.suffix[1:], path.suffix[1:]))


@pytest.mark.parametrize("target_ms", [2000, 6000, 9000, 20000])
def test_rubberband_program_is_not_installed(tmp_path, monkeypatch, target_ms):
    _use_pyrubberband(monkeypatch, _program_missing)
    source, out = tmp_path / "in.wav", tmp_path / "out.wav"
    _tone(source)

    _ffmpeg_audio.change_speed_rubberband(source.as_posix(), out.as_posix(), target_ms)

    assert out.is_file()
    audio = AudioSegment.from_file(out.as_posix())
    assert len(audio) == pytest.approx(target_ms, abs=150)
    # 声音一直持续到末尾，而不是补的静音
    assert audio[-700:-200].rms > 1000


def test_soundfile_cannot_read_the_format(tmp_path, monkeypatch):
    _use_pyrubberband(monkeypatch, _half_length)
    source, out = tmp_path / "in.m4a", tmp_path / "out.m4a"
    _tone(source)

    _ffmpeg_audio.change_speed_rubberband(source.as_posix(), out.as_posix(), 2000)

    assert out.is_file()
    assert len(AudioSegment.from_file(out.as_posix())) == pytest.approx(2000, abs=150)


def test_working_rubberband_is_still_used(tmp_path, monkeypatch):
    _use_pyrubberband(monkeypatch, _half_length)
    monkeypatch.setattr(_ffmpeg_audio, "precise_speed_up_audio", lambda **kw: pytest.fail("ffmpeg was used"))
    source, out = tmp_path / "in.wav", tmp_path / "out.wav"
    _tone(source)

    _ffmpeg_audio.change_speed_rubberband(source.as_posix(), out.as_posix(), 2000)

    assert len(AudioSegment.from_file(out.as_posix())) == SOURCE_MS // 2


@pytest.mark.parametrize("video_ms", [6000, 9000])
def test_background_sound_is_kept_when_the_video_got_longer(tmp_path, monkeypatch, video_ms):
    """Keep background sound + slow down the video, the background is stretched to the new length."""
    _use_pyrubberband(monkeypatch, _program_missing)
    voice, background = tmp_path / "voice.wav", tmp_path / "instrument.wav"
    AudioSegment.silent(duration=video_ms, frame_rate=48000).set_channels(2).export(voice.as_posix(), format="wav")
    _tone(background)

    class Task(AudioMixin):
        cfg = types.SimpleNamespace(
            embed_bgm=True, instrument=background.as_posix(), target_wav=voice.as_posix(),
            cache_folder=tmp_path.as_posix(), loop_backaudio=0, backaudio_volume=0.8,
        )

        def _exit(self):
            return False

        def signal(self, **kwargs):
            pass

    Task()._separate()

    mixed = AudioSegment.from_file(voice.as_posix())
    assert len(mixed) == pytest.approx(video_ms, abs=50)
    assert [mixed[ms:ms + 500].rms > 1000 for ms in range(250, video_ms - 500, 1000)] == [True] * (video_ms // 1000)


def _change_speed_without_rubberband(source, out, target_ms, stretch):
    # 在子进程中运行，None 表示未安装 pyrubberband
    module = None
    if stretch:
        module = types.ModuleType("pyrubberband")
        module.time_stretch = stretch
    sys.modules["pyrubberband"] = module
    _ffmpeg_audio.change_speed_rubberband(source, out, target_ms)


def _run_with_time_limit(*args):
    """Run in a child process, so that a call that never returns fails the test instead of blocking it."""
    process = multiprocessing.get_context("spawn").Process(target=_change_speed_without_rubberband, args=args)
    process.start()
    process.join(30)
    if process.is_alive():
        process.kill()
        process.join()
        pytest.fail("changing the speed did not return")
    return process.exitcode


def _empty(path):
    codec = {"m4a": ["-c:a", "aac"]}.get(path.suffix[1:], [])
    _ffmpeg_audio.runffmpeg(["-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "0", *codec, path.as_posix()])


@pytest.mark.parametrize(
    "ext, stretch",
    [("wav", None), ("wav", _program_missing), ("m4a", _program_missing)],
    ids=["wav-no_package", "wav-no_program", "m4a-no_program"],
)
@pytest.mark.parametrize("target_ms", [2000, 6000])
def test_empty_audio_returns_without_a_file(tmp_path, ext, target_ms, stretch):
    source, out = tmp_path / f"in.{ext}", tmp_path / f"out.{ext}"
    _empty(source)

    assert _run_with_time_limit(source.as_posix(), out.as_posix(), target_ms, stretch) == 0
    assert not out.is_file() or out.stat().st_size == 0


@pytest.mark.parametrize("target_ms", [0, -5, 2000])
def test_unreadable_audio_is_only_logged(tmp_path, monkeypatch, target_ms):
    _use_pyrubberband(monkeypatch, _half_length)
    source, out = tmp_path / "in.m4a", tmp_path / "out.m4a"
    source.write_bytes(b"not audio" * 100)

    _ffmpeg_audio.change_speed_rubberband(source.as_posix(), out.as_posix(), target_ms)

    assert not out.exists()


@pytest.mark.parametrize("target_ms", [0, -5])
@pytest.mark.parametrize("ext", ["wav", "m4a"])
def test_invalid_target_length_makes_no_file(tmp_path, monkeypatch, ext, target_ms):
    # 无法读取视频时长时目标为 0，不能生成 1 毫秒的音频
    _use_pyrubberband(monkeypatch, _program_missing)
    source, out = tmp_path / f"in.{ext}", tmp_path / f"out.{ext}"
    _tone(source)

    _ffmpeg_audio.change_speed_rubberband(source.as_posix(), out.as_posix(), target_ms)

    assert not out.exists()
