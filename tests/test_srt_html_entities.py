from videotrans.util.help_srt import get_subtitle_from_srt


def test_srt_html_entities_are_decoded_after_tag_cleanup():
    srt = (
        "1\n"
        "00:00:01,000 --> 00:00:02,000\n"
        "<i>Tom &amp; Jerry&#39;s</i> &lt;demo&gt; &#x2026;\n"
    )

    result = get_subtitle_from_srt(srt, is_file=False)

    assert result[0]["text"] == "Tom & Jerry's <demo> …"
