from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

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


def _align(tmp_path, monkeypatch, lines, clips, *, video=False, audio=False, speedup=False, video_path=None):
    """Place the dubs of lines, each (start, end, dub length), on the timeline.

    clips holds the real length of each slowed down video clip, by position. No ffmpeg needed.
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
    # With a video path, run the cut worker with the test's ffmpeg and duration stubs.
    monkeypatch.setattr(_rate, "ProcessPoolExecutor", _Pool if video_path is None else ThreadPoolExecutor)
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
        should_audiorate=audio,
        should_video_speedup=speedup,
        novoice_mp4=video_path,
        raw_total_time=lines[-1][1],
        target_audio=(tmp_path / "target.wav").as_posix(),
        cache_folder=tmp_path.as_posix(),
    )
    rate._prepare_data()
    rate._calculate_adjustments()
    if video or speedup:
        rate._video_speeddown()
        if not audio and not speedup:
            assert rate.audio_data == []  # slowing down the video never speeds up a dub
        rate.raw_total_time = sum(clips.values() if isinstance(clips, dict) else clips)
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


@pytest.mark.parametrize(
    ("mode", "limit", "next_line", "first_clip", "start"),
    [
        ("vfr", 10, 6000, 2980, 1000),  # 2x also halves the 2 s before the first line
        ("vfr", 1.5, 6000, 3973, 1333),  # the speed limit applies to the lead-in too
        ("vfr", 1, 6000, 5960, 2000),  # encoding drift alone should not move the line
        ("vfr", 10, 4000, 1980, 980),  # no pause: leave room for the whole dub
        ("cfr", 10, 4000, 2100, 1100),  # keep the existing CFR placement
        ("fallback", 10, 6000, 5960, 2000),
        ("custom", 10, 6000, 5960, 2000),
    ],
)
def test_first_dub_follows_the_sped_up_video(tmp_path, monkeypatch, mode, limit, next_line, first_clip, start):
    def cut(args, *, force_cpu, cmd_dir):
        # Leave the first output missing until the worker retries at normal speed.
        if mode == "fallback" and args[-1] == "clip_0.mp4" and "setpts=PTS" not in args:
            return
        (Path(cmd_dir) / args[-1]).write_bytes(bytes(2048))

    def duration(path):
        return first_clip if Path(path).name == "clip_0.mp4" else 2000

    monkeypatch.setattr(_rate.tools, "runffmpeg", cut)
    monkeypatch.setattr(_rate.tools, "get_video_duration", duration)
    monkeypatch.setitem(_rate.settings, "fps_mode", "cfr" if mode == "cfr" else "vfr")
    monkeypatch.setitem(_rate.settings, "ffmpeg_cmd", "-vf setpts=PTS" if mode == "custom" else "")
    monkeypatch.setitem(_rate.settings, "max_video_speedup_rate", limit)
    lines = [(2000, 4000, 1000), (next_line, next_line + 2000, 2000)]
    times, length = _align(tmp_path, monkeypatch, lines, [first_clip, 2000], speedup=True, video_path=tmp_path / "in.mp4")

    assert times == [(start, start + 1000), (first_clip, first_clip + 2000)]
    assert length == first_clip + 2000


def test_slowed_down_video_keeps_the_dub_of_a_failed_clip(tmp_path, monkeypatch):
    # the second clip is missing from the new video, so the next pause has to absorb its dub
    lines = [(0, 1000, 800), (1000, 1100, 90), (1100, 3000, 700), (3000, 4000, 500)]

    times, length = _align(tmp_path, monkeypatch, lines, [1000, 0, 1900, 1000], video=True)

    assert times == [(0, 800), (1000, 1090), (1090, 1790), (2900, 3400)]
    assert length == 3900


def test_two_subtitles_with_the_same_start_do_not_shift_the_rest(tmp_path, monkeypatch):
    # nothing can be cut for the second line, so there are fewer clips than subtitles
    lines = [(0, 1000, 800), (1000, 1500, 600), (1000, 2000, 1500), (2000, 4000, 900), (4000, 5000, 700)]

    times, length = _align(tmp_path, monkeypatch, lines, {0: 1020, 2: 1520, 3: 2020, 4: 1020}, video=True)

    assert [times[i][0] for i in (0, 2, 3, 4)] == [0, 1020, 2540, 4560]
    assert length == 5580


@pytest.mark.parametrize(
    "modes",
    [
        {"video": True},
        {"speedup": True},
        {"video": True, "audio": True},
        {"audio": True, "speedup": True},
        {"video": True, "speedup": True},
        {"video": True, "audio": True, "speedup": True},
    ],
    ids=lambda modes: "+".join(modes),
)
def test_failed_clip_keeps_its_dub_next_to_two_subtitles_with_the_same_start(tmp_path, monkeypatch, modes):
    # line 2 has no clip because line 3 starts with it, the clip of line 4 failed
    lines = [(0, 1000, 1000), (1000, 1500, 600), (1000, 2000, 1000), (2000, 2100, 400), (2100, 4000, 1000), (4000, 5000, 1000)]

    times, length = _align(tmp_path, monkeypatch, lines, {0: 1020, 2: 1020, 3: 0, 4: 1920, 5: 1020}, **modes)

    # the dub of line 4 is heard in full, and the pause after line 5 makes up for it
    assert [times[i] for i in (0, 2, 3, 4, 5)] == [(0, 1000), (1020, 2020), (2040, 2440), (2440, 3440), (3960, 4960)]
    assert length == 4980


def test_timeline_is_unchanged_when_no_clip_was_made(tmp_path, monkeypatch):
    # the original video is kept in that case
    lines = [(0, 1000, 800), (1000, 2000, 900), (2000, 3000, 700)]

    times, _ = _align(tmp_path, monkeypatch, lines, [0, 0, 0], video=True)

    assert times == [(0, 800), (1000, 1900), (2000, 2700)]


def test_pause_makes_up_for_a_dub_that_is_too_long(tmp_path, monkeypatch):
    # line 1 runs 500 ms over even at top speed, line 2 is followed by a pause
    monkeypatch.setitem(_rate.settings, "max_audio_speed_rate", 1)
    lines = [(0, 1000, 1500), (1000, 1800, 700), (3000, 4000, 900)]

    times, length = _align(tmp_path, monkeypatch, lines, None, audio=True)

    assert times == [(0, 1500), (1500, 2200), (3000, 3900)]
    assert length == 4000
