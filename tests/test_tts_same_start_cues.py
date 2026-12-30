"""Dubbing from subtitles with auto speed-up: cues that share a start time must not delay the rest."""

import pytest

# not just "pydub": conftest puts a mock in its place when it isn't installed
pytest.importorskip("pydub.generators")

from pydub import AudioSegment
from pydub.generators import Sine

from videotrans.configure.config import app_cfg
from videotrans.task._rate import TtsSpeedRate


@pytest.fixture(autouse=True)
def _cli_mode(monkeypatch):
    # print progress messages instead of sending them to the GUI
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")


def _dub(tmp_path, cues):
    """cues: (start, end, length of the dub) in ms"""
    queue = []
    for i, (start, end, dub_ms) in enumerate(cues):
        wav = (tmp_path / f"{i}.wav").as_posix()
        Sine(440, sample_rate=48000).to_audio_segment(duration=dub_ms).set_channels(2).export(wav, format="wav")
        queue.append({"line": i + 1, "text": f"line {i + 1}", "start_time": start, "end_time": end, "filename": wav})
    out = tmp_path / "out.wav"
    TtsSpeedRate(
        queue_tts=queue,
        uuid="same-start",
        should_audiorate=True,
        raw_total_time=cues[-1][1],
        target_audio=out.as_posix(),
        cache_folder=tmp_path.as_posix(),
    ).run()
    return AudioSegment.from_file(out.as_posix())


def _starts_at(audio, ms):
    # 100 ms of silence, then the dub
    return audio[max(0, ms - 110):ms - 10].rms == 0 and audio[ms + 10:ms + 110].rms > 1000


def test_a_pair_with_one_start_time_does_not_delay_later_dubs(tmp_path):
    audio = _dub(tmp_path, [
        (1000, 2000, 700),
        (3000, 5000, 1500),
        (3000, 5000, 1500),
        (7000, 9000, 1500),
        (11000, 13000, 1500),
    ])

    # the pair plays one after the other, and the gap that follows takes up the extra time
    assert _starts_at(audio, 3000)
    assert audio[3010:5990].rms > 1000
    assert _starts_at(audio, 7000)
    assert _starts_at(audio, 11000)
    assert len(audio) == pytest.approx(13000, abs=5)


def test_the_delay_is_made_up_over_several_cues(tmp_path):
    audio = _dub(tmp_path, [
        (0, 2000, 1800),
        (0, 2000, 1800),
        (2000, 4000, 1500),
        (4000, 6000, 1500),
        (8000, 10000, 1500),
    ])

    assert audio[10:6590].rms > 1000
    assert _starts_at(audio, 8000)
    assert len(audio) == pytest.approx(10000, abs=5)


def test_cues_with_their_own_start_times_keep_them(tmp_path):
    # the second dub is longer than its slot and is sped up
    audio = _dub(tmp_path, [
        (500, 2000, 1000),
        (3000, 5000, 3000),
        (5000, 7000, 1500),
        (8000, 9000, 700),
    ])

    assert _starts_at(audio, 500)
    assert _starts_at(audio, 3000)
    assert _starts_at(audio, 8000)
    assert len(audio) == pytest.approx(9000, abs=5)
