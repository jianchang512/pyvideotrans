import pytest

# not just "pydub": conftest puts a mock in its place when it isn't installed
pytest.importorskip("pydub.generators")

from pydub.generators import Sine

from videotrans.configure.config import app_cfg
from videotrans.task import _rate
from videotrans.task._rate import SpeedRate


@pytest.fixture(autouse=True)
def _cli_mode(monkeypatch):
    # print progress messages instead of sending them to the GUI
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")


def _align(tmp_path, monkeypatch, lines, clips, *, video=False):
    """Place the dubs of lines, each (start, end, dub length), on the timeline.

    clips holds the real length of each slowed down video clip. No ffmpeg needed.
    Returns the new (start, end) of every line and the length of the joined audio.
    """

    class _Future:
        def __init__(self, task):
            self.task = task

        def result(self):
            return {**self.task, "actual_duration": clips[self.task["tts_index"]]}

    class _Pool:
        def __init__(self, max_workers):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def submit(self, _cut, task, *args):
            return _Future(task)

    joined = []
    monkeypatch.setattr(_rate, "ProcessPoolExecutor", _Pool)
    monkeypatch.setattr(SpeedRate, "_exec_concat_audio", lambda self, files: joined.extend(files))

    queue = []
    for i, (start, end, dub_ms) in enumerate(lines):
        wav = (tmp_path / f"{i}.wav").as_posix()
        tone = Sine(440, sample_rate=48000).to_audio_segment(duration=dub_ms)
        tone.set_channels(2).export(wav, format="wav")
        queue.append({"line": i + 1, "text": f"line {i + 1}", "start_time": start, "end_time": end, "filename": wav})
    rate = SpeedRate(
        queue_tts=queue,
        should_videorate=video,
        should_audiorate=not video,
        raw_total_time=lines[-1][1],
        target_audio=(tmp_path / "target.wav").as_posix(),
        cache_folder=tmp_path.as_posix(),
    )
    rate._prepare_data()
    rate._calculate_adjustments()
    if video:
        rate._video_speeddown()
        assert rate.audio_data == []  # slowing down the video never speeds up a dub
        rate.raw_total_time = sum(clips)
    rate._concat_audio_aligned()
    length = sum(len(_rate.AudioSegment.from_file(f)) for f in joined)
    return [(it["start_time"], it["end_time"]) for it in rate.queue_tts], length


def test_slowed_down_video_and_dubs_stay_together(tmp_path, monkeypatch):
    # every second line needs slow motion, and ffmpeg makes each clip 20 ms too long
    lines = [(i * 1000, i * 1000 + 1000, 1500 if i % 2 else 800) for i in range(10)]
    clips = [1520 if i % 2 else 1020 for i in range(10)]

    times, length = _align(tmp_path, monkeypatch, lines, clips, video=True)

    clip_starts = [sum(clips[:i]) for i in range(10)]
    assert [start for start, _ in times] == clip_starts
    assert length == sum(clips)


def test_slowed_down_video_keeps_the_dub_of_a_failed_clip(tmp_path, monkeypatch):
    lines = [(0, 1000, 800), (1000, 1100, 90), (1100, 3000, 700)]

    times, _ = _align(tmp_path, monkeypatch, lines, [1000, 0, 1900], video=True)

    assert times == [(0, 800), (1000, 1090), (1100, 1800)]


def test_pause_makes_up_for_a_dub_that_is_too_long(tmp_path, monkeypatch):
    # line 1 runs 500 ms over even at top speed, line 2 is followed by a pause
    monkeypatch.setitem(_rate.settings, "max_audio_speed_rate", 1)
    lines = [(0, 1000, 1500), (1000, 1800, 700), (3000, 4000, 900)]

    times, length = _align(tmp_path, monkeypatch, lines, None)

    assert times == [(0, 1500), (1500, 2200), (3000, 3900)]
    assert length == 4000
