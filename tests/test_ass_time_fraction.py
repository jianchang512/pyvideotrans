from unittest.mock import mock_open

import pytest

from videotrans.util import _srt_parse


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        pytest.param(
            "0:00:01.123", "0:00:02.987", "00:00:01,123 --> 00:00:02,987",
            id="milliseconds",
        ),
        pytest.param(
            "0:00:01.1234", "0:00:01.1249", "00:00:01,123 --> 00:00:01,124",
            id="short-cue-with-extra-precision",
        ),
        pytest.param(
            "0:00:01", "0:00:02.", "00:00:01,000 --> 00:00:02,000",
            id="missing-and-empty-fractions",
        ),
        pytest.param(
            " 0:00:01.12 ", "10:00:00.99", "00:00:01,120 --> 10:00:00,990",
            id="centiseconds-with-whitespace-and-two-digit-hours",
        ),
        pytest.param(
            "0:00:01.5", "0:00:59.999", "00:00:01,500 --> 00:00:59,999",
            id="single-digit-and-last-millisecond-of-minute",
        ),
    ],
)
def test_ass_to_srt_fraction(monkeypatch, start, end, expected):
    ass = (
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        f"Dialogue: 0,{start},{end},Default,,0,0,0,,Example\n"
    )
    files = mock_open(read_data=ass)
    monkeypatch.setattr(_srt_parse, "subtitle_file_encoding", lambda _: "utf-8")
    monkeypatch.setattr(_srt_parse, "open", files, raising=False)

    _srt_parse.ass_to_srt("input.ass", "output.srt")

    srt = "".join(call.args[0] for call in files().write.call_args_list)
    assert srt == f"1\n{expected}\nExample\n\n"
