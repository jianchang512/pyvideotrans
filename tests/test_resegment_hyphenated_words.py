import pytest

from videotrans.process._stt_utils import resegment, resegment2, resegment_for_spk

# The "words" Whisper returns: a new one starts at each space, but also at -, %, / and &,
# and only those after a space begin with one
CASES = [
    ("en", [" a", " well", "-known", " part", "-time", " job"], "a well-known part-time job"),
    ("en", [" Prices", " rose", " 50", "%", " today."], "Prices rose 50% today."),
    ("en", [" yes", " and", "/or", " no", " at", " AT", "&T"], "yes and/or no at AT&T"),
    ("fr", [" Y", " a", "-t", "-il", " un", " problème", " ?"], "Y a-t-il un problème?"),
    # other engines return the words without spaces
    ("en", ["a", "well-known", "part-time", "job"], "a well-known part-time job"),
]


def _words(pieces):
    return [
        {"word": piece, "start": i * 0.3, "end": (i + 1) * 0.3}
        for i, piece in enumerate(pieces)
    ]


def _segments(pieces):
    return [{
        "text": "".join(pieces), "start": 0.0, "end": len(pieces) * 0.3, "words": _words(pieces),
    }]


@pytest.mark.parametrize(("language", "pieces", "expected"), CASES)
def test_resegment(language, pieces, expected):
    result = resegment(texts=_segments(pieces), language=language)

    assert [item["text"].strip() for item in result] == [expected]


@pytest.mark.parametrize(("language", "pieces", "expected"), CASES)
def test_resegment2(language, pieces, expected):
    result = resegment2(
        texts=_segments(pieces), language=language, max_speech_ms=6000, min_speech_ms=1000
    )

    assert [item["text"] for item in result] == [expected]


@pytest.mark.parametrize(("language", "pieces", "expected"), CASES)
def test_resegment_for_spk(language, pieces, expected, tmp_path):
    words = [dict(word, speaker="spk0") for word in _words(pieces)]
    subtitle = tmp_path / "source.srt"

    resegment_for_spk(all_words=words, language=language, subtitle_file=str(subtitle))

    assert subtitle.read_text(encoding="utf-8").splitlines()[2] == expected


def test_segments_stay_separated_without_a_leading_space():
    segments = [
        {"text": " Hello there.", "start": 0.0, "end": 0.6, "words": _words([" Hello", " there."])},
        {"text": "Bye now.", "start": 0.6, "end": 1.2, "words": [
            {"word": "Bye", "start": 0.6, "end": 0.9}, {"word": " now.", "start": 0.9, "end": 1.2},
        ]},
    ]

    result = resegment(texts=segments, language="en")

    assert [item["text"].split() for item in result] == [["Hello", "there.", "Bye", "now."]]
