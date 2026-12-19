from types import SimpleNamespace

import pytest

from videotrans.recognition import _elevenlabs
from videotrans.recognition._elevenlabs import ElevenLabsRecogn


def _exec_with_words(monkeypatch, tmp_path, words):
    client = SimpleNamespace(
        speech_to_text=SimpleNamespace(
            convert=lambda **_kwargs: SimpleNamespace(words=words)
        )
    )
    monkeypatch.setattr(_elevenlabs, "ElevenLabs", lambda **_kwargs: client)
    monkeypatch.setattr(_elevenlabs.httpx, "Client", lambda **_kwargs: object())

    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"")
    recognizer = ElevenLabsRecogn.__new__(ElevenLabsRecogn)
    recognizer.uuid = None
    recognizer.audio_file = str(audio_file)
    recognizer.detect_language = "en"
    recognizer.model_name = "scribe_v1"
    recognizer.proxy_str = None

    return recognizer._exec()


def _word(text, start, end):
    return SimpleNamespace(type="word", text=text, start=start, end=end)


@pytest.mark.parametrize(
    ("words", "expected"),
    [
        (
            [_word("first", None, 0.5)],
            [("first ", 0, 500)],
        ),
        (
            [_word("first", 0.1, 0.3), _word("middle", None, 0.6)],
            [("first middle ", 100, 600)],
        ),
        (
            [_word("first", 0.1, 0.3), _word("last", 0.5, None)],
            [("first last ", 100, 500)],
        ),
        (
            [_word("reversed", 0.6, 0.4)],
            [("reversed ", 600, 600)],
        ),
        (
            [_word("normal", 0.1, 0.3), _word("words", 0.4, 0.7)],
            [("normal words ", 100, 700)],
        ),
    ],
    ids=[
        "first-word-missing-start",
        "middle-word-missing-start",
        "last-word-missing-end",
        "reversed-offsets",
        "normal-offsets-unchanged",
    ],
)
def test_exec_normalizes_word_offsets(monkeypatch, tmp_path, words, expected):
    result = _exec_with_words(monkeypatch, tmp_path, words)

    assert [
        (item["text"], item["start_time"], item["end_time"])
        for item in result
    ] == expected


def test_exec_empty_words_still_returns_empty(monkeypatch, tmp_path):
    assert _exec_with_words(monkeypatch, tmp_path, []) == []
