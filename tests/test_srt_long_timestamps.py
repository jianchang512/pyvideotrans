import pytest

from videotrans.util.help_srt import format_time, get_srt_from_list, ms_to_time_string


def test_millisecond_input_keeps_elapsed_hours_after_one_day():
    assert ms_to_time_string(ms=86_400_000) == "24:00:00,000"


def test_second_input_keeps_elapsed_hours_after_one_day():
    assert ms_to_time_string(seconds=90_061) == "25:01:01,000"


def test_fractional_millisecond_input_keeps_base_rounding_after_one_day():
    assert ms_to_time_string(ms=86_400_000.6) == "24:00:00,000"


def test_millisecond_input_just_under_one_day_is_unchanged():
    assert ms_to_time_string(ms=86_399_999) == "23:59:59,999"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("100:00:00,000", "100:00:00,000"),
        ("123:04:05,678", "123:04:05,678"),
        ("99:59:59,999", "99:59:59,999"),
        ("1:2:3,4", "01:02:03,400"),
        ("", "00:00:00,000"),
    ],
)
def test_format_time_preserves_elapsed_hours(value, expected):
    assert format_time(value) == expected


def test_get_srt_from_list_preserves_elapsed_hours_from_time():
    result = get_srt_from_list([
        {
            "time": "100:00:00,000 --> 100:00:01,000",
            "text": "long subtitle",
        }
    ])

    assert "100:00:00,000 --> 100:00:01,000" in result

