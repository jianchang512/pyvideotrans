from unittest.mock import MagicMock

import pytest

from videotrans.configure.constants import OPENROUTER_ASR_MODELS, OPENROUTER_ASR_WORD_TIMESTAMP_MODELS
from videotrans.recognition import _openrouter as recogn_openrouter

WORD_MODEL = "openai/whisper-large-v3-turbo"
PLAIN_MODEL = "openai/gpt-4o-transcribe"  # its catalog entry lists json only


def _asr(model, language="auto"):
    asr = object.__new__(recogn_openrouter.OpenRouterASR)
    asr.api_key = "sk-or-test"
    asr.model_name = model
    asr.detect_language = language
    asr.is_for_clone = False
    asr.asr_wait = 0
    asr._audio_to_base64 = lambda file: "AAAA"
    asr._exit = lambda: False
    asr.signal = lambda **kwargs: None
    return asr


def _clip(i, start_ms, end_ms):
    return {"line": i + 1, "text": "", "start_time": start_ms, "end_time": end_ms, "filename": f"clip_{i}.wav"}


def test_word_timestamp_models_are_presets():
    word_models = OPENROUTER_ASR_WORD_TIMESTAMP_MODELS.split(",")
    assert word_models and len(word_models) == len(set(word_models))
    assert set(word_models) <= set(OPENROUTER_ASR_MODELS.split(","))
    assert PLAIN_MODEL not in word_models


@pytest.mark.parametrize(("word_timestamps", "expected"), [(True, True), (False, False)])
def test_request_asks_for_word_timestamps_only_when_supported(monkeypatch, word_timestamps, expected):
    post = MagicMock()
    post.return_value.json.return_value = {"text": "hi"}
    monkeypatch.setattr(recogn_openrouter.requests, "post", post)
    _asr(WORD_MODEL)._req("a.wav", word_timestamps=word_timestamps)
    payload = post.call_args.kwargs["json"]
    if expected:
        assert payload["response_format"] == "verbose_json"
        assert payload["timestamp_granularities"] == ["word"]
    else:
        assert "response_format" not in payload
        assert "timestamp_granularities" not in payload


def test_clip_word_times_move_onto_the_source_timeline():
    words = recogn_openrouter.OpenRouterASR._clip_words(
        _clip(0, 10_000, 12_000),
        {"text": "Hello world.", "words": [
            {"word": "Hello", "start": 0.5, "end": 0.9},
            {"word": "world.", "start": 1.0, "end": 9.0},  # past the clip end
            {"word": " ", "start": 1.2, "end": 1.3},
            {"word": "lead", "start": 0.1, "end": 0.2},  # inside the 400 ms lead silence
        ]},
    )
    assert words["start"] == 10.0 and words["end"] == 12.0
    assert [w["word"] for w in words["words"]] == ["Hello", "world.", "lead"]
    assert words["words"][0] == {"word": "Hello", "start": pytest.approx(10.1), "end": pytest.approx(10.5)}
    assert words["words"][1]["end"] == 12.0
    assert words["words"][2]["start"] == 10.0


def test_word_timestamps_resegment_the_transcript():
    asr = _asr(WORD_MODEL, "en")
    asr.cut_audio = lambda: [_clip(0, 0, 3_000), _clip(1, 5_000, 8_000)]
    responses = {
        "clip_0.wav": {"text": "First sentence. Second part", "words": [
            {"word": "First", "start": 0.4, "end": 0.7},
            {"word": "sentence.", "start": 0.7, "end": 1.2},
            {"word": "Second", "start": 2.0, "end": 2.4},
            {"word": "part", "start": 2.4, "end": 2.8},
        ]},
        "clip_1.wav": {"text": "Third", "words": [{"word": "Third", "start": 0.5, "end": 1.0}]},
    }
    asr._req = lambda file, word_timestamps=False: responses[file]
    srt = recogn_openrouter.OpenRouterASR._exec.__wrapped__(asr)
    assert [it["text"].strip() for it in srt] == ["First sentence.", "Second part", "Third"]
    # Times are whole milliseconds; float rounding may shave one off
    times = [(it["start_time"], it["end_time"]) for it in srt]
    for (start, end), (want_start, want_end) in zip(times, [(0, 800), (1600, 2400), (5100, 5600)]):
        assert abs(start - want_start) <= 1 and abs(end - want_end) <= 1, times


def test_responses_without_words_keep_the_vad_clips():
    asr = _asr(WORD_MODEL, "en")
    asr.cut_audio = lambda: [_clip(0, 0, 3_000), _clip(1, 5_000, 8_000)]
    asr._req = lambda file, word_timestamps=False: {"text": f"text of {file}"}
    srt = recogn_openrouter.OpenRouterASR._exec.__wrapped__(asr)
    assert [(it["text"], it["start_time"], it["end_time"]) for it in srt] == [
        ("text of clip_0.wav", 0, 3_000),
        ("text of clip_1.wav", 5_000, 8_000),
    ]


def test_a_rejected_verbose_request_falls_back_to_plain_text():
    asr = _asr(WORD_MODEL, "en")
    asr.cut_audio = lambda: [_clip(0, 0, 3_000)]
    calls = []

    def req(file, word_timestamps=False):
        calls.append(word_timestamps)
        if word_timestamps:
            return {"error": {"message": "verbose_json is not supported"}}
        return {"text": "plain"}

    asr._req = req
    srt = recogn_openrouter.OpenRouterASR._exec.__wrapped__(asr)
    assert calls == [True, False]
    assert [(it["text"], it["start_time"]) for it in srt] == [("plain", 0)]


def test_models_without_word_timestamps_send_one_plain_request_per_clip():
    asr = _asr(PLAIN_MODEL, "en")
    asr.cut_audio = lambda: [_clip(0, 0, 3_000)]
    calls = []
    asr._req = lambda file, word_timestamps=False: calls.append(word_timestamps) or {"text": "plain"}
    srt = recogn_openrouter.OpenRouterASR._exec.__wrapped__(asr)
    assert calls == [False]
    assert srt[0]["text"] == "plain"
