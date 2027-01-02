import pytest

from videotrans.configure._app_settings import AppSettings
from videotrans.configure.config import app_cfg, settings
from videotrans.task._rate import SpeedRate

# The settings window saves the text of its input, a restart turns it into a number
SAVED_VALUES = ["1.5", 1.5]


@pytest.mark.parametrize("value", SAVED_VALUES)
@pytest.mark.parametrize(
    "key", ["max_audio_speed_rate", "max_video_pts_rate", "max_video_speedup_rate"]
)
def test_speed_limit_keeps_its_decimals(key, value):
    # Skip initialization so this test doesn't read or write cfg.json.
    app_settings = object.__new__(AppSettings)
    app_settings[key] = value

    assert app_settings.get(key) == 1.5


@pytest.mark.parametrize("value", SAVED_VALUES)
def test_dub_is_sped_up_to_the_limit(monkeypatch, tmp_path, value):
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setitem(settings, "max_audio_speed_rate", value)
    # 3 s of speech for a subtitle of 1.5 s would need twice the speed
    line = {
        "line": 1,
        "filename": "1.wav",
        "source_duration": 1500,
        "dubb_time": 3000,
    }
    rate = SpeedRate(
        queue_tts=[line], should_audiorate=True, cache_folder=tmp_path.as_posix()
    )

    rate._calculate_adjustments()

    assert rate.audio_data[0]["target_time"] == 2000


@pytest.mark.parametrize(("limit", "target"), [(1, 3000), (1.5, 2000), (3, 1480)])
def test_video_speedup_respects_the_audio_limit(monkeypatch, tmp_path, limit, target):
    from concurrent.futures import ThreadPoolExecutor

    from videotrans.task import _rate

    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setitem(settings, "max_audio_speed_rate", limit)
    monkeypatch.setattr(_rate, "ProcessPoolExecutor", ThreadPoolExecutor)
    # The video was not sped up on this long dub; the measured cut is 20 ms short.
    monkeypatch.setattr(_rate, "_cut_video_get_duration", lambda clip, *args: {**clip, "actual_duration": 1480})
    line = {"filename": "1.wav", "dubb_time": 3000, "source_duration": 1500,
            "start_time_source": 0, "end_time_source": 1500}
    rate = SpeedRate(queue_tts=[line], should_audiorate=True, should_video_speedup=True,
                     cache_folder=tmp_path.as_posix())
    rate._calculate_adjustments()
    rate._video_speeddown()

    assert rate.audio_data[0]["target_time"] == target
