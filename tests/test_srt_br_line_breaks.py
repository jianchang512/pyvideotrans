import pytest

from videotrans.util.help_srt import get_subtitle_from_srt


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Hello<br>world", "Hello\nworld"),
        ("Hello<br/>world", "Hello\nworld"),
        ("Hello<br />world", "Hello\nworld"),
        ("Hello<BR>world", "Hello\nworld"),
        ("Hello<br>\nworld", "Hello\nworld"),
        ("<i>Hello</i><br><i>world</i>", "Hello\nworld"),
        ("Hello<br>", "Hello"),
        ("Hello <br> world", "Hello\nworld"),
        ('Hello<br class="x">world', "Hello\nworld"),
        ("Hello<brx>world", "Helloworld"),
        ("Hello<br-other>world", "Helloworld"),
        ("Hello</br>world", "Hello\nworld"),
        ("你好\u3000<br>\u3000世界", "你好\n世界"),
        ("Hello<br\t/>world", "Hello\nworld"),
    ],
)
def test_srt_br_tags_are_kept_as_line_breaks(text, expected):
    srt = f"1\n00:00:01,000 --> 00:00:02,000\n{text}\n"
    result = get_subtitle_from_srt(srt, is_file=False)
    assert len(result) == 1
    assert result[0]["text"] == expected
