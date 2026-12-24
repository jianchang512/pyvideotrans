import pytest
from videotrans.process._stt_utils import resegment, resegment_for_clone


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


@pytest.fixture(params=[resegment, resegment_for_clone])
def cut(request):
    return request.param


@pytest.mark.parametrize(
    ("gap_seconds", "expected_texts"),
    [
        pytest.param(-0.1, ["First. Tail."], id="overlap"),
        pytest.param(0, ["First. Tail."], id="zero-gap"),
        pytest.param(1.999, ["First. Tail."], id="below-boundary"),
        pytest.param(2, ["First.", "Tail."], id="exact-boundary"),
    ],
)
def test_short_final_cue_respects_two_second_silence(cut, gap_seconds, expected_texts):
    tail_start = 3 + gap_seconds
    result = cut(texts=_texts(
        ("First.", 0, 3),
        ("Tail.", tail_start, tail_start + 0.5),
    ))

    assert [cue["text"].strip() for cue in result] == expected_texts


def test_short_middle_cue_after_long_silence_is_not_merged_backward(cut):
    result = cut(texts=_texts(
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


def test_long_first_cue_with_punctuated_short_tail_splits_at_two_seconds(cut):
    result = cut(texts=_texts(
        ("First.", 0, 6),
        ("Tail.", 8, 8.5),
    ))

    assert [cue["text"].strip() for cue in result] == ["First.", "Tail."]


def test_numeric_continuation_still_splits_after_two_second_silence(cut):
    result = cut(texts=_texts(
        ("Version 1", 0, 3),
        ("2.", 5, 5.5),
    ))

    assert [cue["text"].strip() for cue in result] == ["Version 1", "2."]


@pytest.mark.parametrize(
    ("words", "expected_texts"),
    [
        pytest.param(
            (("One two three.", 0, 4), ("Hi.", 5.999, 6.5), ("Four five six.", 9, 12)),
            ["One two three. Hi.", "Four five six."],
            id="short-cue",
        ),
        pytest.param(
            (("One two three.", 0, 4), ("Hi.", 4.5, 5.5), ("Bye.", 7.499, 8.5)),
            ["One two three.", "Hi. Bye."],
            id="short-tail",
        ),
        pytest.param(
            (("Version 1", 0, 3), ("2 is out.", 4.999, 7)),
            ["Version 1 2 is out."],
            id="number",
        ),
    ],
)
def test_silence_below_two_seconds_is_left_to_the_other_rules(cut, words, expected_texts):
    result = cut(texts=_texts(*words))

    assert [cue["text"].strip() for cue in result] == expected_texts


def test_reply_after_long_silence_keeps_its_first_word(cut):
    # "Yes," ends with a mark, such a word may exceed the time limit
    result = cut(texts=_texts(
        ("I will come", 0, 2),
        ("tomorrow.", 2, 3.5),
        ("Yes,", 11.5, 12),
        ("the door", 12, 13),
        ("is open.", 13, 14),
    ))

    assert [cue["text"].strip() for cue in result] == [
        "I will come tomorrow.",
        "Yes, the door is open.",
    ]
