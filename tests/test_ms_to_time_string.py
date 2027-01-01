import pytest

from videotrans.util._srt_parse import ms_to_time_string


@pytest.mark.parametrize(
    "kwargs, expected",
    [
        ({"ms": 0}, "00:00:00,000"),
        ({"ms": 1500}, "00:00:01,500"),
        ({"ms": 3723004}, "01:02:03,004"),
        # Negative offsets clamp to zero instead of wrapping to 23:59:59
        ({"ms": -1}, "00:00:00,000"),
        ({"ms": -500}, "00:00:00,000"),
        ({"ms": -3600000}, "00:00:00,000"),
        ({"seconds": -5}, "00:00:00,000"),
        ({"ms": 61000, "sepflag": "."}, "00:01:01.000"),
    ],
)
def test_ms_to_time_string(kwargs, expected):
    assert ms_to_time_string(**kwargs) == expected
