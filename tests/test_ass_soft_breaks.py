import pytest

from videotrans.util._srt_parse import ass_to_srt


@pytest.mark.parametrize(
    ("style", "dialogue", "expected"),
    [
        ("", r"One\ntwo\Nthree", "One two\nthree"),
        ("0", r"One\ntwo", "One two"),
        ("1", r"One\ntwo", "One two"),
        ("2", r"One\ntwo", "One\ntwo"),
        ("3", r"One\ntwo", "One two"),
        ("0", r"One\ntwo{\q2}Three\nfour{\q0}Five\nsix",
         "One twoThree\nfourFive six"),
        ("2", r"{\q1}One\ntwo{\q}Three\nfour", "One twoThree\nfour"),
        ("2", r"{\q3}One\ntwo", "One two"),
        ("0", r"{\q 2}One\ntwo", "One\ntwo"),
        ("0", r"\{\q2\}One\ntwo", r"{\q2}One two"),
    ],
)
def test_ass_import_preserves_visible_line_breaks(tmp_path, style, dialogue, expected):
    source = tmp_path / "source.ass"
    target = tmp_path / "target.srt"
    source.write_text(
        "[Script Info]\n" + (f"WrapStyle: {style}\n" if style else "") +
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        f"Dialogue: 0,0:00:01.25,0:00:02.50,Default,Alice,0,0,0,,{dialogue}\n"
        r"Dialogue: 0,0:00:03.00,0:00:04.00,Default,Bob,0,0,0,,Next\ncue" + "\n",
        encoding="utf-8",
    )
    ass_to_srt(source, target, get_speaker=True)
    next_cue = "Next\ncue" if style == "2" else "Next cue"
    assert target.read_text(encoding="utf-8") == (
        f"1\n00:00:01,250 --> 00:00:02,500\n[Alice]{expected}\n\n"
        f"2\n00:00:03,000 --> 00:00:04,000\n[Bob]{next_cue}\n\n"
    )
