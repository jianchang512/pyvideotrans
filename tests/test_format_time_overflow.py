from videotrans.util.help_srt import format_time


def test_format_time_carries_overflow_seconds():
    assert format_time("00:00:75,000") == "00:01:15,000"


def test_format_time_carries_overflow_minutes():
    # 125 minutes used to be truncated to "25", losing an hour.
    assert format_time("00:125:00,000") == "02:05:00,000"
    assert format_time("01:90:90,500") == "02:31:30,500"


def test_format_time_normal_values_unchanged():
    assert format_time("00:00:01,500") == "00:00:01,500"
    assert format_time("1:02:03.25", ".") == "01:02:03.250"
    assert format_time("") == "00:00:00,000"
