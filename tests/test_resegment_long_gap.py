import pytest

from videotrans.process._stt_utils import resegment_for_clone


def word(text, start, end):
    return {"word": text, "start": start, "end": end}


@pytest.mark.parametrize(
    ("words", "expected"),
    [
        (
            [
                word("Hello", 0, 0.5),
                word("there", 0.6, 1.0),
                word("friend.", 1.1, 3.5),
                word("Bye.", 6.0, 6.5),
            ],
            [
                (0, 3500, "Hello there friend."),
                (6000, 6500, "Bye."),
            ],
        ),
        (
            [
                word("One", 0, 1),
                word("two", 1.1, 2),
                word("three.", 2.1, 4),
                word("Hi.", 7, 7.5),
                word("Four", 10, 11),
                word("five", 11.1, 12),
                word("six.", 12.1, 13),
            ],
            [
                (0, 4000, "One two three."),
                (7000, 7500, "Hi."),
                (10000, 13000, "Four five six."),
            ],
        ),
        (
            [
                word("Hello", 0, 0.5),
                word("there", 0.6, 1.0),
                word("friend.", 1.1, 3.5),
                word("Bye.", 8.0, 8.5),
            ],
            [
                (0, 3500, "Hello there friend."),
                (8000, 8500, "Bye."),
            ],
        ),
    ],
)
def test_clone_resegment_keeps_short_cues_after_long_gaps(words, expected):
    texts = [{"text": "", "start": 0, "end": words[-1]["end"], "words": words}]

    result = resegment_for_clone(texts)

    assert [
        (cue["start_time"], cue["end_time"], cue["text"].strip()) for cue in result
    ] == expected


@pytest.mark.parametrize("gap", [1.999, 2.0])
def test_clone_resegment_long_gap_threshold(gap):
    words = [
        word("Hello", 0, 1),
        word("there", 1.1, 2),
        word("friend.", 2.1, 3.5),
        word("Bye.", 3.5 + gap, 4 + gap),
    ]
    texts = [{"text": "", "start": 0, "end": words[-1]["end"], "words": words}]

    result = resegment_for_clone(texts)

    assert len(result) == (1 if gap < 2 else 2)
