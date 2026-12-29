from videotrans.util.help_srt import get_subtitle_from_srt


def test_srt_alignment_does_not_become_spoken_text(tmp_path):
    path = tmp_path / "converted.srt"
    path.write_text(
        "1\n00:00:00,500 --> 00:00:02,000\n{\\an8}<i>Hello</i>\n\n"
        "2\n00:00:02,000 --> 00:00:04,000\n{\\an1}一\n{\\an9}二\n",
        encoding="utf-8",
    )
    cues = get_subtitle_from_srt(path)
    assert [(c["start_time"], c["end_time"], c["text"]) for c in cues] == [
        (500, 2000, "Hello"),
        (2000, 4000, "一\n二"),
    ]


def test_keep_literal_braces_and_non_alignment_text():
    text = r"{name} {\an10} {\answer} {\an0}"
    cue = get_subtitle_from_srt("1\n00:00:00,000 --> 00:00:01,000\n" + text, is_file=False)
    assert cue[0]["text"] == text


def test_clean_only_leading_alignment_tags_before_decoding_entities():
    text = (
        "<i>{\\an8} {\\an2}Title</i>\n"
        "{\\an1}\n"
        "Use {\\an8} here\n"
        "&#123;&#92;an8&#125; example"
    )
    cue = get_subtitle_from_srt("1\n00:00:00,000 --> 00:00:01,000\n" + text, is_file=False)
    assert cue[0]["text"] == "Title\nUse {\\an8} here\n{\\an8} example"


def test_do_not_strip_alignment_examples_in_vtt_or_plain_text():
    text = r"{\an8} example"
    for source in (text, "WEBVTT\n\n00:00.000 --> 00:01.000\n" + text):
        assert get_subtitle_from_srt(source, is_file=False)[0]["text"] == text
