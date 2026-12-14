from videotrans.process._stt_utils import _resegment


def _segment(words):
    return [{
        "text": " ".join(word for word, _, _ in words),
        "start": words[0][1],
        "end": words[-1][2],
        "words": [
            {"word": word, "start": start, "end": end}
            for word, start, end in words
        ],
    }]


def _cues(result):
    return [
        (item["text"].strip(), item["start_time"], item["end_time"])
        for item in result
    ]


def test_short_tail_after_long_gap_stays_separate():
    texts = _segment([
        ("Hello", 0, 0.5),
        ("there", 0.6, 1),
        ("friend.", 1.1, 3.5),
        ("Bye.", 6, 6.5),
    ])

    assert _cues(_resegment(texts)) == [
        ("Hello there friend.", 0, 3500),
        ("Bye.", 6000, 6500),
    ]


def test_short_middle_segment_after_long_gap_stays_separate():
    texts = _segment([
        ("One", 0, 1),
        ("two", 1.1, 2),
        ("three.", 2.1, 4),
        ("Hi.", 7, 7.5),
        ("Four", 10, 11),
        ("five", 11.1, 12),
        ("six.", 12.1, 13),
    ])

    assert _cues(_resegment(texts)) == [
        ("One two three.", 0, 4000),
        ("Hi.", 7000, 7500),
        ("Four five six.", 10000, 13000),
    ]


def test_short_tail_after_short_gap_still_merges():
    texts = _segment([
        ("Hello", 0, 1),
        ("there", 1.1, 2),
        ("friend.", 2.1, 3.5),
        ("Bye.", 5, 5.5),
    ])

    assert _cues(_resegment(texts)) == [
        ("Hello there friend. Bye.", 0, 5500),
    ]


def test_short_middle_segment_after_short_gap_still_merges():
    texts = _segment([
        ("One", 0, 1),
        ("two", 1.1, 2),
        ("three.", 2.1, 4),
        ("Hi.", 5.5, 6),
        ("Four", 8.5, 9.5),
        ("five", 9.6, 10.5),
        ("six.", 10.6, 11.5),
    ])

    assert _cues(_resegment(texts)) == [
        ("One two three. Hi.", 0, 6000),
        ("Four five six.", 8500, 11500),
    ]
