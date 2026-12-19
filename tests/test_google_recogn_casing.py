import pytest

# real packages only: a stub would stay bound inside the imported module
pytest.importorskip("speech_recognition")
pytest.importorskip("pydub.silence")

from videotrans.recognition import _google


class _Audio:
    def __getitem__(self, _slice):
        return self

    def export(self, _filename, format):
        assert format == "wav"


class _AudioFile:
    def __init__(self, _filename):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        pass


class _Recognizer:
    def record(self, _source):
        return object()

    def recognize_google(self, _audio_data, language):
        assert language == "en"
        return "NASA uses iPhone"


def test_google_recognition_preserves_existing_capitalization(monkeypatch, tmp_path):
    monkeypatch.setattr(_google.AudioSegment, "from_wav", lambda _filename: _Audio())
    monkeypatch.setattr(_google.sr, "AudioFile", _AudioFile)
    monkeypatch.setattr(_google.sr, "Recognizer", _Recognizer)

    recognizer = _google.GoogleRecogn(
        audio_file="input.wav",
        cache_folder=tmp_path.as_posix(),
        detect_language="en",
    )
    monkeypatch.setattr(recognizer, "_shorten_voice_old", lambda _audio: [(0, 1000, False)])
    monkeypatch.setattr(recognizer, "signal", lambda **_kwargs: None)

    result = recognizer._exec()

    assert result[0]["text"] == "NASA uses iPhone."
