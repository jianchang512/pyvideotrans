import importlib.util
import math
import sys
import types
from unittest.mock import MagicMock, patch

import pytest

for optional_dependency in ("numpy", "soundfile"):
    try:
        dependency_missing = importlib.util.find_spec(optional_dependency) is None
    except (ImportError, ValueError):
        dependency_missing = optional_dependency not in sys.modules
    if dependency_missing:
        sys.modules[optional_dependency] = MagicMock()

tools_stub = types.ModuleType("videotrans.util.tools")
tools_stub.set_process = MagicMock()
sys.modules.setdefault("videotrans.util.tools", tools_stub)

from videotrans.task._rate import (
    SpeedRate,
    _build_video_setpts_filter,
    build_atempo_filter,
    build_video_speedup_filters,
    validate_video_speedup_factor,
)


@pytest.mark.parametrize("factor", [1, 1.25, "2", 10])
def test_video_speedup_factor_accepts_safe_values(factor):
    assert validate_video_speedup_factor(factor) == float(factor)


@pytest.mark.parametrize(
    "factor",
    [0, 0.99, 10.01, -2, True, None, "fast", math.inf, math.nan],
)
def test_video_speedup_factor_rejects_unsafe_values(factor):
    with pytest.raises((TypeError, ValueError)):
        validate_video_speedup_factor(factor)


def test_video_speedup_builds_synchronized_pitch_preserving_filters():
    video_filter, audio_filter = build_video_speedup_filters(5)

    assert video_filter == "setpts=0.2*PTS"
    assert audio_filter == "atempo=2.0,atempo=2.0,atempo=1.25"


def test_atempo_chain_keeps_every_stage_in_portable_range():
    stages = build_atempo_filter(16).split(",")

    assert stages == ["atempo=2.0"] * 4
    assert all(0.5 <= float(stage.split("=")[1]) <= 2 for stage in stages)


def test_speedup_setpts_is_inverse_of_slow_motion():
    slow_motion = _build_video_setpts_filter(1_000, 2_000)
    speedup = _build_video_setpts_filter(2_000, 1_000)

    assert slow_motion == "setpts=2.0*PTS"
    assert speedup == "setpts=0.5*PTS"


def test_speedup_adjustment_is_bounded_and_slow_motion_behavior_is_unchanged():
    rate = object.__new__(SpeedRate)
    rate.queue_tts = [
        {
            "source_duration": 4_000,
            "dubb_time": 1_000,
            "start_time_source": 0,
            "end_time_source": 4_000,
        }
    ]
    rate.should_audiorate = False
    rate.should_videorate = False
    rate.should_video_speedup = True
    rate.max_audio_speed_rate = 50
    rate.max_video_pts_rate = 10
    rate.max_video_speedup_rate = 3
    rate.audio_data = []
    rate.video_for_clips = []
    rate.uuid = "test"

    rate._calculate_adjustments()

    assert rate.video_for_clips[0]["target_time"] == 1_334
    assert 4_000 / rate.video_for_clips[0]["target_time"] <= 3.01
    assert rate.audio_data == []  # The existing dub is not pitch-shifted or stretched.

    rate.queue_tts[0]["source_duration"] = 1_000
    rate.queue_tts[0]["dubb_time"] = 2_000
    rate.queue_tts[0]["end_time_source"] = 1_000
    rate.should_videorate = True
    rate.should_video_speedup = False
    rate.video_for_clips = []

    rate._calculate_adjustments()

    assert rate.video_for_clips[0]["target_time"] == 2_000


def test_speedup_only_does_not_accelerate_long_dub_after_video_processing(tmp_path):
    rate = object.__new__(SpeedRate)
    rate.queue_tts = [
        {
            "filename": "dub.wav",
            "source_duration": 1_000,
            "dubb_time": 2_000,
            "start_time": 0,
            "end_time": 1_000,
            "start_time_source": 0,
            "end_time_source": 1_000,
        }
    ]
    rate.should_audiorate = False
    rate.should_videorate = False
    rate.should_video_speedup = True
    rate.max_audio_speed_rate = 50
    rate.max_video_pts_rate = 10
    rate.max_video_speedup_rate = 3
    rate.audio_data = []
    rate.video_for_clips = []
    rate.uuid = "test"
    rate.cache_folder = tmp_path.as_posix()
    rate.novoice_mp4_original = "source.mp4"
    rate.preset = "veryfast"
    rate.crf = "18"
    rate.fps_mode = ["-fps_mode", "vfr"]
    rate.audio_speed_rubberband = None

    rate._calculate_adjustments()
    assert rate.video_for_clips[0]["target_time"] == 1_000

    processed_clip = {
        **rate.video_for_clips[0],
        "actual_duration": 1_000,
    }
    future = MagicMock()
    future.result.return_value = processed_clip

    with patch("videotrans.task._rate.ProcessPoolExecutor") as executor:
        executor.return_value.__enter__.return_value.submit.return_value = future
        rate._video_speeddown()
        rate._execute_audio_speedup_rubberband()

    assert rate.audio_data == []
    assert executor.return_value.__enter__.return_value.submit.call_count == 1
