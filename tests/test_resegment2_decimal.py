import pytest

from videotrans.process._stt_utils import resegment, resegment2, resegment_for_spk


def _words(pairs):
    t = 0.0
    words = []
    for text, dur, gap in pairs:
        words.append({"word": text, "start": t, "end": t + dur})
        t += dur + gap
    return [{"text": "x", "start": words[0]["start"], "end": words[-1]["end"], "words": words}]


def _texts(result):
    return [item["text"] for item in result]


def test_a_decimal_split_across_words_stays_one_cue():
    # "3." then "14", 50 ms apart: the period is the decimal point, not a sentence end
    texts = _words([
        ("It", 0.2, 0.05),
        ("costs", 0.3, 0.05),
        ("3.", 0.3, 0.05),
        ("14", 0.3, 0.05),
        ("dollars.", 0.4, 0.0),
    ])
    result = resegment2(
        texts=texts, language="en", max_speech_ms=6000, min_speech_ms=3000
    )
    assert _texts(result) == ["It costs 3. 14 dollars."]


def test_a_short_gap_inside_a_decimal_does_not_split():
    texts = _words([
        ("about", 0.3, 0.05),
        ("3.", 0.2, 0.15),
        ("14", 0.3, 0.0),
    ])
    result = resegment2(
        texts=texts, language="en", max_speech_ms=6000, min_speech_ms=3000
    )
    assert len(result) == 1
    assert "3." in result[0]["text"] and "14" in result[0]["text"]


def test_a_long_pause_between_numbers_splits_the_cue():
    texts = _words([
        ("It ended in", 0.5, 0.0),
        ("2024.", 0.5, 2.0),
        ("2025", 0.5, 0.0),
        ("was different.", 0.5, 0.0),
    ])
    result = resegment2(
        texts=texts, language="en", max_speech_ms=6000, min_speech_ms=3000
    )
    assert _texts(result) == ["It ended in 2024.", "2025 was different."]
    assert result[0]["end_time"] == 1000
    assert result[1]["start_time"] == 3000


def test_a_decimal_does_not_override_the_maximum_duration():
    texts = _words([
        ("3.", 0.9, 0.05),
        ("14", 0.2, 0.0),
    ])
    result = resegment2(
        texts=texts, language="en", max_speech_ms=500, min_speech_ms=200
    )
    assert _texts(result) == ["3.", "14"]


def test_a_real_sentence_end_still_splits():
    texts = _words([
        ("Hello.", 0.4, 0.05),
        ("World", 0.4, 0.0),
    ])
    result = resegment2(
        texts=texts, language="en", max_speech_ms=6000, min_speech_ms=3000
    )
    assert _texts(result) == ["Hello.", "World"]


NUMBER_PAUSES = [
    pytest.param(
        [("It ended in", 0.5, 0), ("2024.", 0.5, 1.6), ("2025", 0.5, 0),
         ("was different.", 1.0, 0)],
        ["It ended in 2024.", "2025 was different."],
        id="long-pause",
    ),
    pytest.param(
        [("It costs", 0.5, 0), ("3.", 0.5, 0.15), ("14", 0.5, 0),
         ("dollars.", 1.0, 0)],
        ["It costs 3. 14 dollars."],
        id="short-pause",
    ),
]


@pytest.mark.parametrize(("words", "expected"), NUMBER_PAUSES)
def test_resegment_number_pause(words, expected):
    result = resegment(texts=_words(words), min_speech_ms=1000)

    assert [cue["text"].strip() for cue in result] == expected


@pytest.mark.parametrize(("words", "expected"), NUMBER_PAUSES)
def test_resegment_for_spk_number_pause(words, expected, tmp_path):
    all_words = [dict(word, speaker="spk0") for word in _words(words)[0]["words"]]
    subtitle = tmp_path / "source.srt"

    resegment_for_spk(all_words=all_words, min_speech_ms=1000, subtitle_file=subtitle)

    cues = subtitle.read_text(encoding="utf-8").strip().split("\n\n")
    assert [cue.splitlines()[2].strip() for cue in cues] == expected
