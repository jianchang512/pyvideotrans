import sys
import types

import pytest

from videotrans.process import _stt_utils
from videotrans.process.stt_faster import faster_whisper


class _Word:
    def __init__(self, word, start, end):
        self.word = word
        self.start = start
        self.end = end


class _Segment:
    def __init__(self, words):
        self.words = [_Word(*word) for word in words]
        self.text = "".join(word[0] for word in words)
        self.start = words[0][1]
        self.end = words[-1][2]


@pytest.mark.parametrize(
    ("language", "words", "expected_text"),
    [
        ("en", [("hello", 0.0, 0.4), ("world", 0.6, 1.0)], "hello world"),
        ("zh", [("你", 0.0, 0.2), ("好", 0.2, 0.4)], "你好"),
    ],
)
def test_secondary_recognition_calls_keyword_only_resegmenter(
    monkeypatch, language, words, expected_text
):
    segment = _Segment(words)
    calls = []
    real_resegment2 = _stt_utils.resegment2

    def resegment2_spy(**kwargs):
        calls.append(kwargs)
        return real_resegment2(**kwargs)

    class _Model:
        def __init__(self, *args, **kwargs):
            pass

        def transcribe(self, *args, **kwargs):
            info = types.SimpleNamespace(language=language, duration_after_vad=segment.end)
            return iter([segment]), info

    zhconv = types.ModuleType("zhconv")
    zhconv.convert = lambda text, _target: text
    faster_whisper_module = types.ModuleType("faster_whisper")
    faster_whisper_module.WhisperModel = _Model
    monkeypatch.setitem(sys.modules, "zhconv", zhconv)
    monkeypatch.setitem(sys.modules, "faster_whisper", faster_whisper_module)
    monkeypatch.setattr(_stt_utils, "resegment2", resegment2_spy)

    result, error = faster_whisper(
        model_name="tiny",
        local_dir="unused",
        audio_file="unused.wav",
        device_name="cpu",
        recogn2_max_speech=6000,
        recogn2_min_speech=200,
    )

    assert error is None
    assert len(calls) == 1
    assert calls[0]["language"] == language
    assert calls[0]["max_speech_ms"] == 6000
    assert calls[0]["min_speech_ms"] == 200
    assert " ".join(cue.text for cue in result) == expected_text
