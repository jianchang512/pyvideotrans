"""No-speed dubbing: fractional milliseconds in a WAV must not add up to subtitle drift."""

import shutil
import struct
import wave

import pytest

pytest.importorskip("pydub.generators")

from videotrans.configure.config import app_cfg
from videotrans.task._rate import SpeedRate


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not found")
@pytest.mark.parametrize("remove_gaps", [False, True])
@pytest.mark.parametrize("extra_frames", [-17, 17])
def test_no_speed_uses_actual_dub_frames(tmp_path, monkeypatch, remove_gaps, extra_frames):
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    frames = 4800 + extra_frames  # slightly shorter or longer than 100 ms
    clips = []
    for i, level in enumerate((1000, -2000)):
        path = tmp_path / f"{i}.wav"
        data = struct.pack("<hh", level, -level) * frames
        with wave.open(str(path), "wb") as wav:
            wav.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
            wav.writeframes(data)
        clips.append((str(path), data))

    queue, expected_times = [], []
    expected_pcm = bytearray()
    for i in range(16):
        path, data = clips[i % 2]
        start_ms = 17 + i * 130
        queue.append({"line": i + 1, "text": "test", "filename": path,
                      "start_time": start_ms, "end_time": start_ms + 100})
        onset = i * frames if remove_gaps else start_ms * 48
        expected_pcm.extend(bytes(onset * 4 - len(expected_pcm)))
        expected_pcm.extend(data)
        expected_times.append((round(onset / 48), round((onset + frames) / 48)))
    total_ms = 2200
    expected_pcm.extend(bytes(total_ms * 48 * 4 - len(expected_pcm)))

    out = tmp_path / "dub.wav"
    result = SpeedRate(queue_tts=queue, uuid="no-speed-frames", remove_silent_mid=remove_gaps,
                       target_audio=str(out), cache_folder=str(tmp_path), raw_total_time=total_ms).run()
    with wave.open(str(out), "rb") as wav:
        assert wav.readframes(wav.getnframes()) == expected_pcm
    assert [(it["start_time"], it["end_time"]) for it in result] == expected_times
