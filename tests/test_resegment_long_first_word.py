import pytest

from videotrans.process._stt_utils import resegment, resegment_for_spk

# The first word alone is longer than max_speech_ms plus the 30% allowance (6.5 s)
CASES = [
    ("en", ["Welcome", " to", " the", " show."], "to the show."),
    ("zh", ["嗯", "大", "家", "好。"], "大家好。"),
]
TIMES = [(0.0, 8.0), (8.0, 8.8), (8.8, 9.6), (9.6, 10.8)]


def _words(pieces):
    return [
        {"word": piece, "start": start, "end": end, "speaker": "spk0"}
        for piece, (start, end) in zip(pieces, TIMES)
    ]


@pytest.mark.parametrize(("language", "pieces", "rest"), CASES)
def test_resegment(language, pieces, rest):
    segments = [{"text": "".join(pieces), "start": 0.0, "end": 10.8, "words": _words(pieces)}]

    result = resegment(texts=segments, language=language, max_speech_ms=5000, min_speech_ms=1000)

    assert [(it["text"].strip(), it["start_time"], it["end_time"]) for it in result] == [
        (pieces[0], 0, 8000),
        (rest, 8000, 10800),
    ]


@pytest.mark.parametrize(("language", "pieces", "rest"), CASES)
def test_resegment_for_spk(language, pieces, rest, tmp_path):
    subtitle = tmp_path / "source.srt"

    resegment_for_spk(all_words=_words(pieces), language=language, max_speech_ms=5000,
                      min_speech_ms=1000, subtitle_file=str(subtitle))

    assert subtitle.read_text(encoding="utf-8") == (
        f"1\n00:00:00,000 --> 00:00:08,000\n{pieces[0]}\n\n"
        f"2\n00:00:08,000 --> 00:00:10,800\n{rest}"
    )
