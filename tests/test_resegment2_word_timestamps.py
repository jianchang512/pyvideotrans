from videotrans.process._stt_utils import resegment2


def test_secondary_resegment_accepts_faster_whisper_segments():
    texts = [
        {
            "text": "Hello world.",
            "start": 0.0,
            "end": 0.9,
            "words": [
                {"word": " Hello", "start": 0.0, "end": 0.35},
                {"word": " world.", "start": 0.36, "end": 0.9},
            ],
        },
        {
            "text": "How are you?",
            "start": 1.0,
            "end": 2.0,
            "words": [
                {"word": " How", "start": 1.0, "end": 1.3},
                {"word": " are", "start": 1.31, "end": 1.55},
                {"word": " you?", "start": 1.56, "end": 2.0},
            ],
        },
    ]

    result = resegment2(
        texts=texts, language="en", max_speech_ms=6000, min_speech_ms=3000
    )

    assert [(item.text, item.start_time, item.end_time) for item in result] == [
        ("Hello world.", 0, 900),
        ("How are you?", 1000, 2000),
    ]
    assert all("▁" not in item.text for item in result)


def test_secondary_resegment_falls_back_to_segment_text():
    texts = [{
        "text": "Fallback text.",
        "start": 2.25,
        "end": 3.5,
        "words": [],
    }]

    result = resegment2(
        texts=texts, language="en", max_speech_ms=6000, min_speech_ms=3000
    )

    assert [(item.text, item.start_time, item.end_time) for item in result] == [
        ("Fallback text.", 2250, 3500),
    ]
