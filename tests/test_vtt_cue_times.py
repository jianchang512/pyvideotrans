from videotrans.util.help_srt import get_subtitle_from_srt


def test_webvtt_cue_times_without_hours(tmp_path):
    path = tmp_path / "captions.vtt"
    path.write_text(
        "WEBVTT\n\nintro\n00:01.250 --> 00:03.500 align:start\nFirst\n\n"
        "59:59.900 --> 01:00:00.100\nSecond\n",
        encoding="utf-8",
    )
    cues = get_subtitle_from_srt(path)
    assert [(cue["start_time"], cue["end_time"], cue["text"]) for cue in cues] == [
        (1250, 3500, "First"),
        (3599900, 3600100, "Second"),
    ]


def test_short_time_range_without_webvtt_header_stays_plain_text():
    text = "00:01.250 --> 00:03.500\nFirst"
    assert get_subtitle_from_srt(text, is_file=False)[0]["text"] == text
