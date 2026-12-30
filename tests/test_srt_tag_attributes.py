import pytest

from videotrans.util.help_srt import get_subtitle_from_srt


INEQUALITY = "For 0<x<10 and y>2, use the first formula."


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('<font color="#ffff00">Hello</font>', "Hello"),
        ("<i>x</i>", "x"),
        ("a < b > c", "a < b > c"),
        ("<3", "<3"),
        (INEQUALITY, INEQUALITY),
        (f"<i>{INEQUALITY}</i>", INEQUALITY),
        ("-1 < x <= 0.5 or y > 2", "-1 < x <= 0.5 or y > 2"),
        ("0<x<=.5: use it if y>2", "0<x<=.5: use it if y>2"),
        ("If 0<x<10, use <b>the first</b> formula.", "If 0<x<10, use the first formula."),
        ('<font face="A<2">Hello</font>', "Hello"),
        ('<font color="red" <b>Hello</b></font>', "Hello"),
        ("<i<b>Hello</b></i>", "Hello"),
        ("Part 3<v Host <3>Hello</v>", "Part 3Hello"),
        ("Part 3<c.red<3>Hello</c>", "Part 3Hello"),
        ("Part 3<i<3>Hello</i>", "Part 3Hello"),
        ("Part 3<i<00:00:01.000>Hello</i>", "Part 3Hello"),
    ],
)
def test_srt_tags_are_removed_without_removing_non_tag_text(text, expected):
    srt = f"1\n00:00:01,000 --> 00:00:02,000\n{text}\n"
    result = get_subtitle_from_srt(srt, is_file=False)
    assert len(result) == 1
    assert result[0]["text"] == expected
