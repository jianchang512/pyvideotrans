from videotrans.util._srt_parse import ass_to_srt


def _convert(tmp_path, dialogues, get_speaker=False):
    ass = tmp_path / "drawing.ass"
    ass.write_text(
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        + "\n".join(dialogues),
        encoding="utf-8",
    )
    srt = tmp_path / "drawing.srt"
    ass_to_srt(ass.as_posix(), srt.as_posix(), get_speaker)
    return srt.read_text(encoding="utf-8")


def test_drawing_text_is_removed_and_numbering_stays_contiguous(tmp_path):
    dialogues = [
        r"Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,{\p1}m 0 0 l 10 10{\p0}",
        r"Dialogue: 0,0:00:03.00,0:00:04.00,Default,,0,0,0,,{\p1}m 0 0 l 20 20",
        r"Dialogue: 0,0:00:05.00,0:00:06.00,Default,,0,0,0,,Before\N{\p1}m 0 0{\p0}After\Nline",
        r"Dialogue: 0,0:00:07.00,0:00:08.00,Default,,0,0,0,,{\pos(1,2)\pbo3}Positioned",
        r"Dialogue: 0,0:00:09.00,0:00:10.00,Default,,0,0,0,,{\p4}m 1 1{\p0}Visible",
        r"Dialogue: 0,0:00:11.00,0:00:12.00,Default,,0,0,0,,{\p1\p0}Last tag wins",
    ]

    assert _convert(tmp_path, dialogues) == (
        "1\n00:00:05,000 --> 00:00:06,000\nBefore\nAfter\nline\n\n"
        "2\n00:00:07,000 --> 00:00:08,000\nPositioned\n\n"
        "3\n00:00:09,000 --> 00:00:10,000\nVisible\n\n"
        "4\n00:00:11,000 --> 00:00:12,000\nLast tag wins\n\n"
    )


def test_blank_lines_do_not_split_an_srt_cue(tmp_path):
    dialogues = [
        r"Dialogue: 0,0:00:01.23,0:00:04.56,Default,,0,0,0,,Hello\N\N你好",
        r"Dialogue: 0,0:00:05.00,0:00:06.00,Default,,0,0,0,,Before\N{\p1}m 0 0{\p0}\h\NAfter",
    ]

    assert _convert(tmp_path, dialogues) == (
        "1\n00:00:01,230 --> 00:00:04,560\nHello\n你好\n\n"
        "2\n00:00:05,000 --> 00:00:06,000\nBefore\nAfter\n\n"
    )


def test_speaker_is_only_added_to_nonempty_text(tmp_path):
    dialogues = [
        r"Dialogue: 0,0:00:01.00,0:00:02.00,Default,Drawing,0,0,0,,{\p1}m 0 0{\p0}",
        r"Dialogue: 0,0:00:03.00,0:00:04.00,Default,Override,0,0,0,,{\an8}",
        r"Dialogue: 0,0:00:05.00,0:00:06.00,Default,Speaker,0,0,0,,Spoken",
    ]

    assert _convert(tmp_path, dialogues, get_speaker=True) == (
        "1\n00:00:05,000 --> 00:00:06,000\n[Speaker]Spoken\n\n"
    )


def test_drawing_mode_accepts_empty_negative_and_spaced_arguments(tmp_path):
    dialogues = [
        r"Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,{\p1}m 0 0{\p}Empty",
        r"Dialogue: 0,0:00:03.00,0:00:04.00,Default,,0,0,0,,{\p1}m 0 0{\p-1}Negative",
        r"Dialogue: 0,0:00:05.00,0:00:06.00,Default,,0,0,0,,{\p1}m 0 0{\p 0}Zero",
        r"Dialogue: 0,0:00:07.00,0:00:08.00,Default,,0,0,0,,{\p 1}m 0 0{\p0}Positive",
    ]

    assert _convert(tmp_path, dialogues) == (
        "1\n00:00:01,000 --> 00:00:02,000\nEmpty\n\n"
        "2\n00:00:03,000 --> 00:00:04,000\nNegative\n\n"
        "3\n00:00:05,000 --> 00:00:06,000\nZero\n\n"
        "4\n00:00:07,000 --> 00:00:08,000\nPositive\n\n"
    )
