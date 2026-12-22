import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from google.genai import errors
from tenacity import RetryError, stop_after_attempt, wait_none

try:
    import videotrans.process.vad  # noqa: F401
except ImportError:
    sys.modules["videotrans.process.vad"] = MagicMock()

from videotrans.configure.excepts import StopRetry
from videotrans.recognition import _gemini
from videotrans.recognition._gemini import GeminiRecogn


def _recognizer():
    recognizer = GeminiRecogn.__new__(GeminiRecogn)
    recognizer.proxy_str = ""
    recognizer.detect_language = "en"
    recognizer.model_name = "gemini-test"
    recognizer.cache_folder = "/unused"
    recognizer.asr_wait = 0
    recognizer.is_for_clone = False
    return recognizer


def _uploaded_file(name="files/audio"):
    return SimpleNamespace(
        name=name,
        uri=f"mock://{name}",
        mime_type="audio/wav",
    )


def _client(upload_effect, output_text="transcript"):
    client = MagicMock()
    client.files.upload.side_effect = upload_effect
    client.interactions.create.return_value = SimpleNamespace(
        steps=[], output_text=output_text
    )
    return client


class FakeAudio:
    def __init__(self, duration_ms):
        self.duration_ms = duration_ms
        self.slices = []

    def __len__(self):
        return self.duration_ms

    def __getitem__(self, bounds):
        chunk = MagicMock()
        self.slices.append((bounds.start, bounds.stop, chunk))
        return chunk


@pytest.fixture(autouse=True)
def fixed_retry_policy(monkeypatch):
    monkeypatch.setattr(GeminiRecogn._req.retry, "stop", stop_after_attempt(2))
    monkeypatch.setattr(GeminiRecogn._req.retry, "wait", wait_none())
    monkeypatch.setattr(GeminiRecogn._req.retry, "sleep", lambda _: None)


@pytest.mark.parametrize("duration_ms", [299999, 300000])
def test_cut_at_or_below_five_minutes_returns_source_without_vad(
    monkeypatch, duration_ms
):
    recognizer = _recognizer()
    recognizer.audio_file = "/audio/source.wav"
    audio = FakeAudio(duration_ms)
    vad = MagicMock()
    monkeypatch.setattr(_gemini.AudioSegment, "from_wav", MagicMock(return_value=audio))
    monkeypatch.setattr(_gemini, "get_speech_timestamp_silero", vad)

    chunks = recognizer._cut()

    assert chunks == [
        {
            "line": 1,
            "text": "",
            "start_time": 0,
            "end_time": duration_ms,
            "startraw": "00:00:00,000",
            "endraw": _gemini.ms_to_time_string(ms=duration_ms),
            "time": (
                "00:00:00,000 --> "
                f"{_gemini.ms_to_time_string(ms=duration_ms)}"
            ),
            "filename": "/audio/source.wav",
        }
    ]
    vad.assert_not_called()
    assert audio.slices == []


def test_cut_long_audio_uses_vad_offsets_and_exports_chunks(monkeypatch, tmp_path):
    recognizer = _recognizer()
    recognizer.audio_file = "/audio/source.wav"
    recognizer.cache_folder = str(tmp_path)
    audio = FakeAudio(360001)
    timestamps = [(1000, 61000), (70000, 360000)]
    vad = MagicMock(return_value=timestamps)
    monkeypatch.setattr(_gemini.AudioSegment, "from_wav", MagicMock(return_value=audio))
    monkeypatch.setattr(_gemini, "get_speech_timestamp_silero", vad)
    monkeypatch.setattr(_gemini.time, "time", lambda: 123.5)

    chunks = recognizer._cut()

    clip_dir = tmp_path / "clip_123.5"
    assert chunks == [
        {
            "line": 1,
            "text": "",
            "start_time": 1000,
            "end_time": 61000,
            "startraw": "00:00:01,000",
            "endraw": "00:01:01,000",
            "time": "00:00:01,000 --> 00:01:01,000",
            "filename": f"{clip_dir}/audio_0.wav",
        },
        {
            "line": 2,
            "text": "",
            "start_time": 70000,
            "end_time": 360000,
            "startraw": "00:01:10,000",
            "endraw": "00:06:00,000",
            "time": "00:01:10,000 --> 00:06:00,000",
            "filename": f"{clip_dir}/audio_1.wav",
        },
    ]
    vad.assert_called_once_with(
        input_wav="/audio/source.wav",
        threshold=0.45,
        min_speech_duration_ms=60000,
        max_speech_duration_ms=300000,
        min_silent_duration_ms=2000,
    )
    assert [(start, end) for start, end, _chunk in audio.slices] == timestamps
    for index, (_start, _end, chunk) in enumerate(audio.slices):
        chunk.export.assert_called_once_with(
            f"{clip_dir}/audio_{index}.wav", format="wav"
        )


def test_cut_long_audio_falls_back_to_source_when_vad_is_empty(
    monkeypatch, tmp_path
):
    recognizer = _recognizer()
    recognizer.audio_file = "/audio/source.wav"
    recognizer.cache_folder = str(tmp_path)
    audio = FakeAudio(300001)
    warning = MagicMock()
    monkeypatch.setattr(_gemini.AudioSegment, "from_wav", MagicMock(return_value=audio))
    monkeypatch.setattr(_gemini, "get_speech_timestamp_silero", lambda **_kwargs: [])
    monkeypatch.setattr(_gemini.logger, "warning", warning)

    chunks = recognizer._cut()

    assert chunks == [
        {
            "line": 1,
            "text": "",
            "start_time": 0,
            "end_time": 300001,
            "startraw": "00:00:00,000",
            "endraw": "00:05:00,001",
            "time": "00:00:00,000 --> 00:05:00,001",
            "filename": "/audio/source.wav",
        }
    ]
    warning.assert_called_once_with(
        "VAD returned no speech segments; using the original audio file"
    )
    assert audio.slices == []
    assert list(tmp_path.iterdir()) == []


def test_transient_api_error_retries_instead_of_returning_none(monkeypatch):
    unavailable = errors.APIError(503, {"message": "unavailable"})
    client = _client([unavailable, _uploaded_file()])
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(return_value=client))

    assert _recognizer()._req("chunk.wav") == ([], "transcript")
    assert client.files.upload.call_count == 2


def test_persistent_transient_api_error_is_raised(monkeypatch):
    timeout = errors.APIError(504, {"message": "gateway timeout"})
    client = _client(timeout)
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(return_value=client))

    with pytest.raises(RetryError) as exc_info:
        _recognizer()._req("chunk.wav")

    assert exc_info.value.last_attempt.exception() is timeout


def test_permanent_api_error_is_not_retried(monkeypatch):
    bad_request = errors.APIError(400, {"message": "bad request"})
    client = _client(bad_request)
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(return_value=client))

    with pytest.raises(StopRetry):
        _recognizer()._req("chunk.wav")

    assert client.files.upload.call_count == 1


def test_uploaded_file_is_deleted_when_interaction_fails(monkeypatch):
    uploaded = _uploaded_file()
    client = _client([uploaded])
    client.interactions.create.side_effect = StopRetry("request failed")
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(return_value=client))

    with pytest.raises(StopRetry):
        _recognizer()._req("chunk.wav")

    client.files.delete.assert_called_once_with(
        name="files/audio",
        config={"http_options": {"timeout": 30000}},
    )
    client.close.assert_called_once_with()


def test_cleanup_error_does_not_mask_success(monkeypatch):
    client = _client([_uploaded_file()])
    client.files.delete.side_effect = RuntimeError("cleanup failed")
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(return_value=client))

    assert _recognizer()._req("chunk.wav") == ([], "transcript")
    client.close.assert_called_once_with()


def test_long_recognition_skips_none_segment_and_keeps_first_word_start(monkeypatch):
    recognizer = _recognizer()
    recognizer._cut = lambda: [
        {"filename": "silent.wav", "start_time": 0, "end_time": 300000},
        {"filename": "speech.wav", "start_time": 300000, "end_time": 360000},
    ]
    word = SimpleNamespace(text="hello", start_offset="1s", end_offset="2s")
    responses = iter([(None, None), ([word], "hello")])
    recognizer._req = lambda _filename: next(responses)
    recognizer.signal = MagicMock()
    captured = {}

    def fake_resegment(**kwargs):
        captured.update(kwargs)
        return ["result"]

    monkeypatch.setattr(_gemini, "resegment", fake_resegment)

    assert recognizer._exec() == ["result"]
    assert captured["texts"][0]["start"] == 301.0
    assert captured["texts"][0]["end"] == 302.0
    assert captured["texts"][0]["words"] == [
        {"word": "hello", "start": 301.0, "end": 302.0}
    ]
    recognizer.signal.assert_called_once_with(
        text="hello...\n",
        type="subtitle",
    )
