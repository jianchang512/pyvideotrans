import pytest

from videotrans.util.help_srt import get_subtitle_from_srt


def _parse_text(text, *, separator="."):
    header = "WEBVTT\n\n" if separator == "." else "1\n"
    subtitle = f"{header}00:00:00{separator}000 --> 00:00:05{separator}000\n{text}\n"
    return get_subtitle_from_srt(subtitle, is_file=False)[0]["text"]


def test_vtt_voice_and_inline_timestamp_tags_are_removed():
    assert _parse_text("<v Bob>Hello <00:00:02.000>world") == "Hello world"


def test_youtube_vtt_inline_timestamps_keep_word_spacing():
    text = "<00:00:00.000><c> Hello</c><00:00:01.520><c> world</c><00:00:03.000><c> today</c>"
    assert _parse_text(text) == "Hello world today"


@pytest.mark.parametrize(
    ("tag", "expected"),
    [
        ("<00:02.000>", "before after"),
        ("<00:00:02.000>", "before after"),
        ("<123:00:02.000>", "before after"),
        ("<2.000>", "before <2.000>after"),
        ("<00:60.000>", "before <00:60.000>after"),
        ("<１２:00:02.000>", "before <１２:00:02.000>after"),
        ("<00:0２.000>", "before <00:0２.000>after"),
        ("<00:02.０００>", "before <00:02.０００>after"),
        ("<00:00:60.000>", "before <00:00:60.000>after"),
        ("<00:00:02.00>", "before <00:00:02.00>after"),
        ("<00:00:02.0000>", "before <00:00:02.0000>after"),
        ("<00:00:02,000>", "before <00:00:02,000>after"),
        ("<1:00:02.000>", "before <1:00:02.000>after"),
    ],
)
def test_only_webvtt_timestamp_forms_are_removed(tag, expected):
    assert _parse_text(f"before {tag}after") == expected


@pytest.mark.parametrize(
    "text",
    [
        "A cue with no tags",
        "2 < 3 > 1",
    ],
)
def test_non_timestamp_text_is_unchanged(text):
    assert _parse_text(text) == text


def test_srt_cues_use_the_shared_timestamp_tag_cleanup():
    assert _parse_text("Hello <00:00:02.000>world", separator=",") == "Hello world"
