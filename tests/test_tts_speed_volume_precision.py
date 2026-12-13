import pytest

from videotrans.tts._base import BaseTTS
from videotrans.tts._doubao2 import Doubao2TTS

PERCENTAGES = [
    ("+1%", 1.01),
    ("+4%", 1.04),
    ("+5%", 1.05),
    ("-5%", 0.95),
    ("+15%", 1.15),
    ("-25%", 0.75),
    ("+0%", 1.0),
    ("+50%", 1.5),
    ("-50%", 0.5),
]


@pytest.mark.parametrize("rate, expected", PERCENTAGES)
def test_speed_preserves_whole_percent_precision(rate, expected):
    tts = BaseTTS(queue_tts=[{"text": "hello", "rate": rate}])

    assert tts.get_speed() == expected


@pytest.mark.parametrize("volume, expected", PERCENTAGES)
def test_volume_preserves_whole_percent_precision(volume, expected):
    tts = BaseTTS(queue_tts=[{"text": "hello", "volume": volume}])

    assert tts.get_volume() == expected


@pytest.mark.parametrize("percentage", range(-50, 51))
def test_doubao2_preserves_every_whole_speed_and_volume_percent(percentage):
    tts = Doubao2TTS(
        queue_tts=[
            {
                "text": "hello",
                "rate": f"{percentage:+d}%",
                "volume": f"{percentage:+d}%",
            }
        ]
    )

    assert tts.speed == percentage
    assert tts.volume == percentage
