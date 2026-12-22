import pytest
from videotrans.process._stt_utils import resegment_for_clone


def _texts(*words):
    return [{
        "text": "",
        "start": words[0][1],
        "end": words[-1][2],
        "words": [
            {"word": text, "start": start, "end": end}
            for text, start, end in words
        ],
    }]


@pytest.mark.parametrize(
    ("gap_seconds", "expected_texts"),
    [
        pytest.param(-0.1, ["First. Tail."], id="overlap"),
        pytest.param(0, ["First. Tail."], id="zero-gap"),
        pytest.param(1.999, ["First. Tail."], id="below-boundary"),
        pytest.param(2, ["First.", "Tail."], id="exact-boundary"),
    ],
)
def test_short_final_cue_respects_two_second_silence(gap_seconds, expected_texts):
    tail_start = 3 + gap_seconds
    result = resegment_for_clone(texts=_texts(
        ("First.", 0, 3),
        ("Tail.", tail_start, tail_start + 0.5),
    ))

    assert [cue["text"].strip() for cue in result] == expected_texts


def test_short_middle_cue_after_long_silence_is_not_merged_backward():
    result = resegment_for_clone(texts=_texts(
        ("One", 0, 1),
        ("two", 1.1, 2),
        ("three.", 2.1, 4),
        ("Hi.", 7, 7.5),
        ("Four", 10, 11),
        ("five", 11.1, 12),
        ("six.", 12.1, 13),
    ))

    assert [cue["text"].strip() for cue in result] == [
        "One two three.",
        "Hi.",
        "Four five six.",
    ]


def test_long_first_cue_with_punctuated_short_tail_splits_at_two_seconds():
    result = resegment_for_clone(texts=_texts(
        ("First.", 0, 6),
        ("Tail.", 8, 8.5),
    ))

    assert [cue["text"].strip() for cue in result] == ["First.", "Tail."]


def test_numeric_continuation_still_splits_after_two_second_silence():
    result = resegment_for_clone(texts=_texts(
        ("Version 1", 0, 3),
        ("2.", 5, 5.5),
    ))

    assert [cue["text"].strip() for cue in result] == ["Version 1", "2."]
