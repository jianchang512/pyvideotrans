import pytest

from videotrans.process._stt_utils import origin_end, resegment


@pytest.mark.parametrize("words", [[], [{}], [{"word": "   ", "start": 2.25, "end": 3.5}]])
def test_mixed_segments_preserve_untimed_text_and_timestamps(words):
    segments = [
        {"text": "Hello.", "start": 0, "end": 1,
         "words": [{"word": "Hello.", "start": 0, "end": 1}]},
        {"text": "Keep this sentence.", "start": 2.25, "end": 3.5, "words": words},
    ]

    result = resegment(texts=segments, min_speech_ms=500)

    assert [item["text"].strip() for item in result] == ["Hello.", "Keep this sentence."]
    assert [(item["start_time"], item["end_time"]) for item in result] == [(0, 1000), (2250, 3500)]
    assert result[1]["time"] == "00:00:02,250 --> 00:00:03,500"
    assert all(origin_end not in item["text"] for item in result)


def test_mixed_segments_preserve_untimed_text_with_default_durations():
    segments = [
        {"text": "Hello.", "start": 0, "end": 1,
         "words": [{"word": "Hello.", "start": 0, "end": 1}]},
        {"text": "Keep this sentence.", "start": 2, "end": 3, "words": []},
    ]

    result = resegment(texts=segments)

    assert " ".join(item["text"] for item in result).split() == ["Hello.", "Keep", "this", "sentence."]
    assert result[-1]["end_time"] == 3000
