from videotrans.process._stt_utils import resegment_for_clone as _resegment


def _timestamps(result):
    return [(item["start_time"], item["end_time"]) for item in result]


def test_short_last_chunk_after_two_second_gap_stays_separate():
    segments = [{
        "text": "First. Last.",
        "start": 0,
        "end": 5.5,
        "words": [
            {"word": "First.", "start": 0, "end": 3},
            {"word": "Last.", "start": 5, "end": 5.5},
        ],
    }]

    result = _resegment(segments)

    assert [item["text"].strip() for item in result] == ["First.", "Last."]
    assert _timestamps(result) == [(0, 3000), (5000, 5500)]


def test_overlapping_short_last_chunk_can_still_merge():
    segments = [{
        "text": "First. Last.",
        "start": 0,
        "end": 3.2,
        "words": [
            {"word": "First.", "start": 0, "end": 3},
            {"word": "Last.", "start": 2.5, "end": 3.2},
        ],
    }]

    result = _resegment(segments)

    assert [item["text"].strip() for item in result] == ["First. Last."]
    assert _timestamps(result) == [(0, 3200)]


def test_merge_pass_keeps_short_chunk_after_two_second_gap_separate():
    segments = [{
        "text": "First. Middle. Third fourth.",
        "start": 0,
        "end": 16,
        "words": [
            {"word": "First.", "start": 0, "end": 3},
            {"word": "Middle.", "start": 5, "end": 5.5},
            {"word": "Third", "start": 13, "end": 13.5},
            {"word": "fourth.", "start": 15.5, "end": 16},
        ],
    }]

    result = _resegment(segments)

    assert [item["text"].strip() for item in result] == [
        "First.",
        "Middle.",
        "Third fourth.",
    ]
    assert _timestamps(result) == [(0, 3000), (5000, 5500), (13000, 16000)]
