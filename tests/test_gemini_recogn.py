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
    return recognizer


def _client(upload_effect, output_text="transcript"):
    client = MagicMock()
    client.files.upload.side_effect = upload_effect
    client.interactions.create.return_value = SimpleNamespace(
        steps=[], output_text=output_text
    )
    return client


@pytest.fixture(autouse=True)
def fixed_retry_policy(monkeypatch):
    monkeypatch.setattr(GeminiRecogn._req.retry, "stop", stop_after_attempt(2))
    monkeypatch.setattr(GeminiRecogn._req.retry, "wait", wait_none())
    monkeypatch.setattr(GeminiRecogn._req.retry, "sleep", lambda _: None)


def test_req_retries_503_then_returns_success(monkeypatch):
    unavailable = errors.APIError(503, {"message": "unavailable"})
    uploaded = SimpleNamespace(uri="mock://audio", mime_type="audio/wav")
    client = _client([unavailable, uploaded])
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(return_value=client))

    result = _recognizer()._req("unused.wav")

    assert result == ([], "transcript")
    assert client.files.upload.call_count == 2


def test_req_persistent_503_surfaces_original_error(monkeypatch):
    unavailable = errors.APIError(503, {"message": "unavailable"})
    client = _client(unavailable)
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(return_value=client))

    with pytest.raises(RetryError) as exc_info:
        _recognizer()._req("unused.wav")

    assert exc_info.value.last_attempt.exception() is unavailable
    assert client.files.upload.call_count == GeminiRecogn._req.retry.stop.max_attempt_number


def test_req_stop_code_is_not_retried(monkeypatch):
    bad_request = errors.APIError(400, {"message": "bad request"})
    client = _client(bad_request)
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(return_value=client))

    with pytest.raises(StopRetry):
        _recognizer()._req("unused.wav")

    assert client.files.upload.call_count == 1
