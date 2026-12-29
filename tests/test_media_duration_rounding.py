import pytest

from videotrans.util import _ffprobe


@pytest.mark.parametrize(
    ("name", "reported", "expected"),
    [
        ("clip.mp4", "3.294958", 3295),
        ("clip.mp4", "3.294400", 3294),
        ("dub.wav", "1.999958", 2000),
    ],
)
def test_duration_is_rounded_to_the_nearest_ms(monkeypatch, name, reported, expected):
    monkeypatch.setattr(_ffprobe, "runffprobe", lambda cmd: reported)

    assert _ffprobe._get_ms_from_media(name) == expected


def test_measured_clips_add_up_in_a_long_video(monkeypatch):
    # 1500 slowed down clips at 23.976 fps, 30 to 129 frames each. The dubs are placed by the sum of
    # these lengths, so cutting off every fraction would leave them more than half a second early
    seconds = [(30 + i % 100) * 1001 / 24000 for i in range(1500)]
    reported = iter(f"{s:.6f}" for s in seconds)
    monkeypatch.setattr(_ffprobe, "runffprobe", lambda cmd: next(reported))

    total = sum(_ffprobe.get_video_duration("clip.mp4") for _ in seconds)

    assert abs(total - sum(seconds) * 1000) < 20
