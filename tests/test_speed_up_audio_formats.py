"""Speeding up audio with ffmpeg must work for every audio extension the app accepts."""

import array
import base64
import itertools
import shutil
import struct
import subprocess
import sys

import pytest

# conftest.py 在未安装 pydub 时放入的是 mock，其中没有该子模块
pytest.importorskip("pydub.audio_segment")

from videotrans.configure.constants import AUDIO_EXITS

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg and ffprobe are required"
)

TARGET_MS = 2000
RATE = 8000


def _run(*cmd):
    return subprocess.run(cmd, check=True, capture_output=True).stdout


def _make_audio(path, *args):
    """Write 4 seconds of audio: 440 Hz in the first half, 880 Hz in the second half."""
    _run("ffmpeg", "-y", "-v", "error", "-f", "lavfi",
         "-i", "aevalsrc='0.5*sin(2*PI*t*if(lt(t,2),440,880))':d=4:s=48000",
         *args, "-ac", "2", "-strict", "experimental", str(path))


def _streams(path, field):
    return _run("ffprobe", "-v", "error", "-show_entries", f"stream={field}", "-of", "csv=p=0", str(path)).decode().split()


def _frequency(samples):
    crossings = sum((a < 0) != (b < 0) for a, b in itertools.pairwise(samples))
    return crossings / 2 / (len(samples) / RATE)


@pytest.mark.parametrize("ext", AUDIO_EXITS + ["FLAC"])
def test_fallback_speeds_up_every_accepted_extension(tmp_path, monkeypatch, ext):
    from videotrans.util import _ffmpeg_audio

    # 未安装 pyrubberband 时使用 ffmpeg 变速
    monkeypatch.setitem(sys.modules, "pyrubberband", None)
    source, out = tmp_path / f"talk.{ext}", tmp_path / f"out.{ext}"
    _make_audio(source)

    _ffmpeg_audio.change_speed_rubberband(source.as_posix(), out.as_posix(), TARGET_MS)

    assert out.is_file()
    pcm = array.array("h", _run("ffmpeg", "-v", "error", "-i", str(out), "-f", "s16le", "-ac", "1", "-ar", str(RATE), "-"))
    assert len(pcm) / RATE * 1000 == pytest.approx(TARGET_MS, abs=150)
    # 音频是被加速而不是被截断：后半段的声音仍在
    assert _frequency(pcm[int(0.3 * RATE):int(0.7 * RATE)]) == pytest.approx(440, rel=0.05)
    assert _frequency(pcm[int(1.3 * RATE):int(1.7 * RATE)]) == pytest.approx(880, rel=0.05)


def test_a_cover_picture_is_left_out(tmp_path):
    from videotrans.util._ffmpeg_audio import precise_speed_up_audio

    png = _run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:size=64x64", "-frames:v", "1",
               "-c:v", "png", "-f", "image2pipe", "-")
    mime = b"image/png"
    picture = struct.pack(">II", 3, len(mime)) + mime + struct.pack(">IIIIII", 0, 64, 64, 24, 0, len(png)) + png
    source, out = tmp_path / "talk.ogg", tmp_path / "out.ogg"
    _make_audio(source, "-metadata:s:a", "METADATA_BLOCK_PICTURE=" + base64.b64encode(picture).decode())
    assert sorted(_streams(source, "codec_type")) == ["audio", "video"]

    precise_speed_up_audio(file_path=source.as_posix(), out=out.as_posix(), target_duration_ms=TARGET_MS)

    assert _streams(out, "codec_type") == ["audio"]


@pytest.mark.parametrize("ext, codec", [("wav", "pcm_s16le"), ("mp3", "mp3"), ("m4a", "aac"), ("wma", "wmav2")])
def test_output_codec_matches_the_extension(tmp_path, ext, codec):
    from videotrans.util._ffmpeg_audio import precise_speed_up_audio

    source, out = tmp_path / "talk.wav", tmp_path / f"out.{ext}"
    _make_audio(source)

    precise_speed_up_audio(file_path=source.as_posix(), out=out.as_posix(), target_duration_ms=TARGET_MS)

    assert _streams(out, "codec_name") == [codec]
