"""Keep the input media timeline when preparing audio for recognition and separation."""

import shutil
import struct
import subprocess
import wave
from types import SimpleNamespace

import pytest

from videotrans.configure.config import app_cfg, settings
from videotrans.task._stage_prepare import PrepareMixin

pytestmark = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")),
                                reason="ffmpeg and ffprobe are required")


@pytest.mark.parametrize("delay_ms", [0, 1200])
@pytest.mark.parametrize("container, codec", [("mkv", "pcm_s16le"), ("mp4", "aac")])
def test_split_audio_preserves_stream_start(tmp_path, monkeypatch, delay_ms, container, codec):
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setitem(settings, "ffmpeg_cmd", "")
    source = tmp_path / f"video.{container}"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
                    "-i", "color=black:size=64x64:rate=25:d=4",
                    "-itsoffset", str(delay_ms / 1000), "-f", "lavfi",
                    "-i", "aevalsrc=0.25*sin(2*PI*311*t)|0.25*sin(2*PI*733*t):d=2:s=48000",
                    "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-c:a", codec,
                    str(source)], check=True)
    # The model stage is not needed; a pair of existing valid WAV stems skips it,
    # allowing preview of both real extraction outputs.
    stems = [tmp_path / f"{name}.wav" for name in ("vocal", "instrument")]
    for stem in stems:
        with wave.open(str(stem), "wb") as f:
            f.setparams((2, 2, 44100, 0, "NONE", "not compressed"))
            f.writeframes(bytes(441 * 4))
    mono = tmp_path / "mono.wav"
    task = PrepareMixin()
    task.cfg = SimpleNamespace(name=str(source), source_wav=str(mono), cache_folder=str(tmp_path),
                               vocal=str(stems[0]), instrument=str(stems[1]))
    task._split_audio_byraw(True)

    for path, rate, channels in [(mono, 16000, 1), (tmp_path / "441000_ac2_raw.wav", 44100, 2)]:
        with wave.open(str(path), "rb") as w:
            frames = w.getnframes()
            assert (w.getframerate(), w.getnchannels()) == (rate, channels)
            pcm = struct.unpack("<" + "h" * frames * channels, w.readframes(frames))
        onset = next(i // channels for i, value in enumerate(pcm) if abs(value) > 100)
        # AAC priming and resampling may differ by a few samples/ms.
        assert onset / rate * 1000 == pytest.approx(delay_ms, abs=35)
        assert frames / rate * 1000 == pytest.approx(delay_ms + 2000, abs=40)
        # The first channel's actual signal remains at the original pitch.
        segment = pcm[int((delay_ms + 250) * rate / 1000) * channels:
                      int((delay_ms + 750) * rate / 1000) * channels:channels]
        assert len(segment) == rate // 2
        if channels == 2:
            freq = sum((a < 0) != (b < 0) for a, b in zip(segment, segment[1:]))
            assert freq == pytest.approx(311, abs=4)


@pytest.mark.parametrize("audio_only", [False, True])
def test_split_audio_normalizes_nonzero_container_start(tmp_path, monkeypatch, audio_only):
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setitem(settings, "ffmpeg_cmd", "")
    source = tmp_path / "source.mkv"
    video = [] if audio_only else ["-itsoffset", "3", "-f", "lavfi", "-i",
                                  "color=black:size=64x64:rate=25:d=4"]
    # A common nonzero timestamp origin must not create three seconds of
    # additional silence in otherwise aligned video or standalone audio.
    subprocess.run(["ffmpeg", "-v", "error", "-y", *video,
                    "-itsoffset", "3", "-f", "lavfi", "-i", "sine=f=311:d=2:r=48000",
                    "-c:a", "pcm_s16le", str(source)], check=True)
    mono = tmp_path / "mono.wav"
    task = PrepareMixin()
    task.cfg = SimpleNamespace(name=str(source), source_wav=str(mono))
    task._split_audio_byraw()
    with wave.open(str(mono), "rb") as f:
        assert (f.getnchannels(), f.getframerate(), f.getnframes()) == (1, 16000, 32000)
        assert max(abs(v) for v in struct.unpack("<160h", f.readframes(160))) > 100


@pytest.mark.parametrize("delay_ms", [0, 1200])
def test_split_audio_does_not_fill_midstream_packet_gap(tmp_path, monkeypatch, delay_ms):
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setitem(settings, "ffmpeg_cmd", "")
    gap_audio = tmp_path / "packets.mkv"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=311:d=2:r=48000",
                    "-af", "aselect=not(between(t\\,0.8\\,1.4))", "-c:a", "pcm_s16le",
                    str(gap_audio)], check=True)
    source = tmp_path / "video.mkv"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    "color=black:size=64x64:rate=25:d=4",
                    "-itsoffset", str(delay_ms / 1000), "-i", str(gap_audio),
                    "-c:v", "libx264", "-c:a", "copy", str(source)], check=True)
    # Preserve the existing concatenation of actual packets, rather than
    # introducing silence in the middle of the recording.
    reference = tmp_path / "reference.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(source), "-vn",
                    "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(reference)], check=True)
    mono = tmp_path / "mono.wav"
    task = PrepareMixin()
    task.cfg = SimpleNamespace(name=str(source), source_wav=str(mono))
    task._split_audio_byraw()
    with wave.open(str(reference), "rb") as f:
        original = f.readframes(f.getnframes())
    with wave.open(str(mono), "rb") as f:
        actual = f.readframes(f.getnframes())
    padding = delay_ms * 16 * 2
    assert len(actual) == padding + len(original)
    if padding:
        # Resampler filter transients can differ only close to the first
        # samples. The rest of the waveform must be unchanged.
        assert actual[:padding - 160] == bytes(padding - 160)
        assert actual[padding + 160:] == original[160:]
    else:
        assert actual == original
