from videotrans.util.help_srt import ms_to_time_string


def test_millisecond_input_keeps_elapsed_hours_after_one_day():
    assert ms_to_time_string(ms=86_400_000) == "24:00:00,000"


def test_second_input_keeps_elapsed_hours_after_one_day():
    assert ms_to_time_string(seconds=90_061) == "25:01:01,000"


def test_fractional_millisecond_input_keeps_base_rounding_after_one_day():
    assert ms_to_time_string(ms=86_400_000.6) == "24:00:00,000"


def test_millisecond_input_just_under_one_day_is_unchanged():
    assert ms_to_time_string(ms=86_399_999) == "23:59:59,999"

