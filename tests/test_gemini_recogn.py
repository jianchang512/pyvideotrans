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
    uploaded = SimpleNamespace(
        name="files/audio", uri="mock://audio", mime_type="audio/wav"
    )
    client = _client([unavailable, uploaded])
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(return_value=client))

    result = _recognizer()._req("unused.wav")

    assert result == ([], "transcript")
    assert client.files.upload.call_count == 2


def test_req_retries_500_then_returns_success(monkeypatch):
    internal_error = errors.APIError(500, {"message": "internal error"})
    uploaded = SimpleNamespace(
        name="files/audio", uri="mock://audio", mime_type="audio/wav"
    )
    client = _client([internal_error, uploaded])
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


@pytest.mark.parametrize("status_code", [400, 403, 404])
def test_req_stop_code_is_not_retried(monkeypatch, status_code):
    permanent_error = errors.APIError(status_code, {"message": "permanent error"})
    client = _client(permanent_error)
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(return_value=client))

    with pytest.raises(StopRetry):
        _recognizer()._req("unused.wav")

    assert client.files.upload.call_count == 1


def test_req_deletes_uploaded_file_before_close(monkeypatch):
    events = []
    uploaded = SimpleNamespace(
        name="files/success", uri="mock://audio", mime_type="audio/wav"
    )
    client = _client([uploaded])
    client.files.delete.side_effect = lambda **_: events.append("delete")
    client.close.side_effect = lambda: events.append("close")
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(return_value=client))

    result = _recognizer()._req("unused.wav")

    assert result == ([], "transcript")
    client.files.delete.assert_called_once_with(
        name="files/success",
        config={"http_options": {"timeout": 30000}},
    )
    assert events == ["delete", "close"]


def test_req_deletes_each_retry_upload_after_request_error(monkeypatch):
    request_error = RuntimeError("request failed")
    clients = []
    for attempt in range(2):
        uploaded = SimpleNamespace(
            name=f"files/attempt-{attempt}",
            uri=f"mock://audio-{attempt}",
            mime_type="audio/wav",
        )
        client = _client([uploaded])
        client.interactions.create.side_effect = request_error
        clients.append(client)
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(side_effect=clients))

    with pytest.raises(RetryError) as exc_info:
        _recognizer()._req("unused.wav")

    assert exc_info.value.last_attempt.exception() is request_error
    for attempt, client in enumerate(clients):
        client.files.delete.assert_called_once_with(
            name=f"files/attempt-{attempt}",
            config={"http_options": {"timeout": 30000}},
        )
        client.close.assert_called_once_with()


def test_req_delete_error_does_not_change_success(monkeypatch):
    uploaded = SimpleNamespace(
        name="files/success", uri="mock://audio", mime_type="audio/wav"
    )
    client = _client([uploaded])
    client.files.delete.side_effect = RuntimeError("delete failed")
    warning_log = MagicMock()
    monkeypatch.setattr(_gemini.logger, "warning", warning_log)
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(return_value=client))

    result = _recognizer()._req("unused.wav")

    assert result == ([], "transcript")
    warning_log.assert_called_once_with(
        "Failed to delete uploaded file files/success: delete failed"
    )
    client.close.assert_called_once_with()


def test_req_delete_error_does_not_mask_request_error(monkeypatch):
    request_error = StopRetry("request failed")
    uploaded = SimpleNamespace(
        name="files/failure", uri="mock://audio", mime_type="audio/wav"
    )
    client = _client([uploaded])
    client.interactions.create.side_effect = request_error
    client.files.delete.side_effect = RuntimeError("delete failed")
    warning_log = MagicMock()
    monkeypatch.setattr(_gemini.logger, "warning", warning_log)
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(return_value=client))

    with pytest.raises(StopRetry) as exc_info:
        _recognizer()._req("unused.wav")

    assert exc_info.value is request_error
    warning_log.assert_called_once_with(
        "Failed to delete uploaded file files/failure: delete failed"
    )
    client.close.assert_called_once_with()


def test_req_close_error_does_not_change_success(monkeypatch):
    uploaded = SimpleNamespace(
        name="files/success", uri="mock://audio", mime_type="audio/wav"
    )
    client = _client([uploaded])
    client.close.side_effect = RuntimeError("close failed")
    warning_log = MagicMock()
    monkeypatch.setattr(_gemini.logger, "warning", warning_log)
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(return_value=client))

    result = _recognizer()._req("unused.wav")

    assert result == ([], "transcript")
    warning_log.assert_called_once_with("Failed to close Gemini client: close failed")


def test_req_close_error_does_not_mask_request_error(monkeypatch):
    request_error = StopRetry("request failed")
    uploaded = SimpleNamespace(
        name="files/failure", uri="mock://audio", mime_type="audio/wav"
    )
    client = _client([uploaded])
    client.interactions.create.side_effect = request_error
    client.close.side_effect = RuntimeError("close failed")
    warning_log = MagicMock()
    monkeypatch.setattr(_gemini.logger, "warning", warning_log)
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(return_value=client))

    with pytest.raises(StopRetry) as exc_info:
        _recognizer()._req("unused.wav")

    assert exc_info.value is request_error
    warning_log.assert_called_once_with("Failed to close Gemini client: close failed")


def test_req_does_not_delete_when_upload_fails(monkeypatch):
    upload_error = StopRetry("upload failed")
    client = _client(upload_error)
    monkeypatch.setattr(_gemini.genai, "Client", MagicMock(return_value=client))

    with pytest.raises(StopRetry) as exc_info:
        _recognizer()._req("unused.wav")

    assert exc_info.value is upload_error
    client.files.delete.assert_not_called()
    client.close.assert_called_once_with()


@pytest.mark.parametrize("empty_text", [None, "", "   "])
def test_exec_skips_empty_chunk_preview(monkeypatch, empty_text):
    recognizer = _recognizer()
    chunks = [
        {"filename": "first.wav", "start_time": 1500},
        {"filename": "second.wav", "start_time": 3000},
    ]
    word = SimpleNamespace(
        text="hello world", start_offset="0.5s", end_offset="0.9s"
    )
    responses = iter([([word], "hello world"), ([], empty_text)])
    signals = []
    captured = {}
    sentinel = object()

    recognizer._cut = lambda: chunks
    recognizer._req = lambda _filename: next(responses)
    recognizer.signal = lambda **kwargs: signals.append(kwargs)

    def fake_resegment(**kwargs):
        captured["texts"] = kwargs["texts"]
        return sentinel

    monkeypatch.setattr(_gemini, "resegment", fake_resegment)

    result = recognizer._exec()

    assert result is sentinel
    assert signals == [{"text": "hello world...\n", "type": "subtitle"}]
    assert captured["texts"][0]["words"] == [
        {"word": "hello world", "start": 2.0, "end": 2.4}
    ]


@pytest.mark.parametrize(
    ("chunk_words", "expected_start", "expected_end", "expected_words"),
    [
        (
            [
                [("one", 0.25, 0.5), ("two", 0.5, 0.75)],
                [("three", 0.25, 0.5), ("four", 0.5, 1.0)],
            ],
            0.75,
            3.0,
            [
                {"word": "one", "start": 0.75, "end": 1.0},
                {"word": "two", "start": 1.0, "end": 1.25},
                {"word": "three", "start": 2.25, "end": 2.5},
                {"word": "four", "start": 2.5, "end": 3.0},
            ],
        ),
        (
            [[], [("one", 0.25, 0.5), ("two", 0.5, 0.75)]],
            2.25,
            2.75,
            [
                {"word": "one", "start": 2.25, "end": 2.5},
                {"word": "two", "start": 2.5, "end": 2.75},
            ],
        ),
        (
            [[("one", 0.25, 0.5), ("two", 0.5, 0.75)], []],
            0.75,
            1.25,
            [
                {"word": "one", "start": 0.75, "end": 1.0},
                {"word": "two", "start": 1.0, "end": 1.25},
            ],
        ),
        (
            [[(None, 0.0, 0.2), ("one", 0.25, 0.5)], [("two", 0.5, 0.75)]],
            0.75,
            2.75,
            [
                {"word": "one", "start": 0.75, "end": 1.0},
                {"word": "two", "start": 2.5, "end": 2.75},
            ],
        ),
        (
            [[("  ", 0.0, 0.2), ("one", 0.25, 0.5)], [("two", 0.5, 0.75)]],
            0.75,
            2.75,
            [
                {"word": "one", "start": 0.75, "end": 1.0},
                {"word": "two", "start": 2.5, "end": 2.75},
            ],
        ),
        (
            [[("first", None, 0.25), ("one", 0.25, 0.5)], []],
            0.5,
            1.0,
            [
                {"word": "first", "start": 0.5, "end": 0.75},
                {"word": "one", "start": 0.75, "end": 1.0},
            ],
        ),
        (
            [[("one", 0.0, 0.25), ("middle", None, 0.5)], []],
            0.5,
            1.0,
            [
                {"word": "one", "start": 0.5, "end": 0.75},
                {"word": "middle", "start": 0.75, "end": 1.0},
            ],
        ),
        (
            [[("one", 0.0, 0.25), ("last", 0.5, None)], []],
            0.5,
            1.0,
            [
                {"word": "one", "start": 0.5, "end": 0.75},
                {"word": "last", "start": 1.0, "end": 1.0},
            ],
        ),
        (
            [[("one", 0.0, 0.25), ("middle", "abc", 0.5)], []],
            0.5,
            1.0,
            [
                {"word": "one", "start": 0.5, "end": 0.75},
                {"word": "middle", "start": 0.75, "end": 1.0},
            ],
        ),
        (
            [[("later", 0.5, 0.75), ("wider", 0.25, 1.0)], []],
            0.75,
            1.5,
            [
                {"word": "later", "start": 1.0, "end": 1.25},
                {"word": "wider", "start": 0.75, "end": 1.5},
            ],
        ),
        (
            [[("one", 0.0, 0.25), ("middle", "", 0.5)], []],
            0.5,
            1.0,
            [
                {"word": "one", "start": 0.5, "end": 0.75},
                {"word": "middle", "start": 0.75, "end": 1.0},
            ],
        ),
        (
            [[("back", 0.5, 0.25)], []],
            1.0,
            1.0,
            [{"word": "back", "start": 1.0, "end": 1.0}],
        ),
        ([[(None, 0.0, 0.25), ("", 0.25, 0.5), ("   ", 0.5, 0.75)], []], 0.0, 0.0, []),
    ],
)
def test_exec_sets_bounds_from_collected_absolute_words(
    monkeypatch, chunk_words, expected_start, expected_end, expected_words
):
    recognizer = _recognizer()
    chunks = [
        {"filename": "first.wav", "start_time": 500},
        {"filename": "second.wav", "start_time": 2000},
    ]
    responses = iter(
        [
            (
                [
                    SimpleNamespace(
                        text=text,
                        start_offset=(
                            start if isinstance(start, str) else None if start is None else f"{start}s"
                        ),
                        end_offset=(
                            end if isinstance(end, str) else None if end is None else f"{end}s"
                        ),
                    )
                    for text, start, end in words
                ],
                "",
            )
            for words in chunk_words
        ]
    )
    captured = {}
    sentinel = object()

    recognizer._cut = lambda: chunks
    recognizer._req = lambda _filename: next(responses)

    def fake_resegment(**kwargs):
        captured["texts"] = kwargs["texts"]
        return sentinel

    monkeypatch.setattr(_gemini, "resegment", fake_resegment)

    result = recognizer._exec()

    assert result is sentinel
    assert captured["texts"][0]["start"] == expected_start
    assert captured["texts"][0]["end"] == expected_end
    assert captured["texts"][0]["words"] == expected_words


def test_exec_uses_chunk_text_when_word_annotations_are_missing(monkeypatch):
    recognizer = _recognizer()
    recognizer._cut = lambda: [
        {"filename": "chunk.wav", "start_time": 0, "end_time": 4000}
    ]
    recognizer._req = lambda _filename: ([], "  Hello there. How are you?  ")
    recognizer.signal = lambda **_kwargs: None
    captured = {}
    sentinel = object()
    warning = MagicMock()

    def fake_resegment(**kwargs):
        captured["texts"] = kwargs["texts"]
        return sentinel

    monkeypatch.setattr(_gemini, "resegment", fake_resegment)
    monkeypatch.setattr(_gemini.logger, "warning", warning)

    result = recognizer._exec()

    assert result is sentinel
    assert captured["texts"][0]["words"] == [
        {"word": "Hello", "start": 0.0, "end": pytest.approx(4.0 * 5 / 21)},
        {
            "word": "there.",
            "start": pytest.approx(4.0 * 5 / 21),
            "end": pytest.approx(4.0 * 11 / 21),
        },
        {
            "word": "How",
            "start": pytest.approx(4.0 * 11 / 21),
            "end": pytest.approx(4.0 * 14 / 21),
        },
        {
            "word": "are",
            "start": pytest.approx(4.0 * 14 / 21),
            "end": pytest.approx(4.0 * 17 / 21),
        },
        {
            "word": "you?",
            "start": pytest.approx(4.0 * 17 / 21),
            "end": 4.0,
        },
    ]
    assert captured["texts"][0]["start"] == 0.0
    assert captured["texts"][0]["end"] == 4.0
    warning.assert_called_once_with(
        "Gemini returned no word timestamps for chunk.wav"
    )


def test_exec_keeps_word_and_text_only_chunks_in_order(monkeypatch):
    recognizer = _recognizer()
    chunks = [
        {"filename": "first.wav", "start_time": 0, "end_time": 4000},
        {"filename": "second.wav", "start_time": 5000, "end_time": 9000},
    ]
    word = SimpleNamespace(text="first", start_offset="1s", end_offset="2s")
    responses = iter([([word], "first"), ([], "Second. Third?")])
    recognizer._cut = lambda: chunks
    recognizer._req = lambda _filename: next(responses)
    recognizer.signal = lambda **_kwargs: None
    captured = {}
    sentinel = object()

    def fake_resegment(**kwargs):
        captured["texts"] = kwargs["texts"]
        return sentinel

    monkeypatch.setattr(_gemini, "resegment", fake_resegment)

    result = recognizer._exec()

    assert result is sentinel
    assert captured["texts"][0]["words"] == [
        {"word": "first", "start": 1.0, "end": 2.0},
        {
            "word": "Second.",
            "start": 5.0,
            "end": pytest.approx(5.0 + 4.0 * 7 / 13),
        },
        {
            "word": "Third?",
            "start": pytest.approx(5.0 + 4.0 * 7 / 13),
            "end": 9.0,
        },
    ]


def test_exec_uses_chunk_text_when_all_annotations_are_blank(monkeypatch):
    recognizer = _recognizer()
    chunks = [{"filename": "chunk.wav", "start_time": 2000, "end_time": 6000}]
    words = [
        SimpleNamespace(text="   ", start_offset="0s", end_offset="1s"),
        SimpleNamespace(text=None, start_offset="1s", end_offset="2s"),
    ]
    recognizer._cut = lambda: chunks
    recognizer._req = lambda _filename: (words, "Kept one. Kept two.")
    recognizer.signal = lambda **_kwargs: None
    captured = {}
    sentinel = object()

    def fake_resegment(**kwargs):
        captured["texts"] = kwargs["texts"]
        return sentinel

    monkeypatch.setattr(_gemini, "resegment", fake_resegment)

    result = recognizer._exec()

    assert result is sentinel
    assert captured["texts"][0]["words"] == [
        {"word": "Kept", "start": 2.0, "end": pytest.approx(3.0)},
        {"word": "one.", "start": pytest.approx(3.0), "end": pytest.approx(4.0)},
        {"word": "Kept", "start": pytest.approx(4.0), "end": pytest.approx(5.0)},
        {"word": "two.", "start": pytest.approx(5.0), "end": 6.0},
    ]


def test_exec_text_fallback_uses_start_when_chunk_end_is_missing(monkeypatch):
    recognizer = _recognizer()
    recognizer._cut = lambda: [{"filename": "chunk.wav", "start_time": 2500}]
    recognizer._req = lambda _filename: ([], "Kept one. Kept two.")
    recognizer.signal = lambda **_kwargs: None
    captured = {}
    sentinel = object()

    def fake_resegment(**kwargs):
        captured["texts"] = kwargs["texts"]
        return sentinel

    monkeypatch.setattr(_gemini, "resegment", fake_resegment)

    result = recognizer._exec()

    assert result is sentinel
    assert captured["texts"][0]["words"] == [
        {"word": "Kept", "start": 2.5, "end": 2.5},
        {"word": "one.", "start": 2.5, "end": 2.5},
        {"word": "Kept", "start": 2.5, "end": 2.5},
        {"word": "two.", "start": 2.5, "end": 2.5},
    ]


@pytest.mark.parametrize("empty_text", [None, "", "   "])
def test_exec_does_not_add_fallback_for_empty_chunk_text(monkeypatch, empty_text):
    recognizer = _recognizer()
    recognizer._cut = lambda: [
        {"filename": "chunk.wav", "start_time": 1000, "end_time": 3000}
    ]
    recognizer._req = lambda _filename: ([], empty_text)
    recognizer.signal = lambda **_kwargs: None
    captured = {}
    sentinel = object()
    warning = MagicMock()

    def fake_resegment(**kwargs):
        captured["texts"] = kwargs["texts"]
        return sentinel

    monkeypatch.setattr(_gemini, "resegment", fake_resegment)
    monkeypatch.setattr(_gemini.logger, "warning", warning)

    result = recognizer._exec()

    assert result is sentinel
    assert captured["texts"][0]["words"] == []
    warning.assert_not_called()


def test_exec_text_fallback_collapses_newlines(monkeypatch):
    recognizer = _recognizer()
    recognizer._cut = lambda: [
        {"filename": "chunk.wav", "start_time": 0, "end_time": 4000}
    ]
    recognizer._req = lambda _filename: ([], "First line.\n\nSecond line.")
    recognizer.signal = lambda **_kwargs: None
    captured = {}
    sentinel = object()

    def fake_resegment(**kwargs):
        captured["texts"] = kwargs["texts"]
        return sentinel

    monkeypatch.setattr(_gemini, "resegment", fake_resegment)

    result = recognizer._exec()

    assert result is sentinel
    words = captured["texts"][0]["words"]
    assert [word["word"] for word in words] == ["First", "line.", "Second", "line."]
    assert all("\n" not in word["word"] for word in words)


def test_exec_text_only_chunk_obeys_resegment_limits(monkeypatch, tmp_path):
    recognizer = _recognizer()
    recognizer.cache_folder = str(tmp_path)
    recognizer.detect_language = "en"
    transcript = (
        "Alpha bravo charlie delta echo foxtrot. "
        "Golf hotel india juliet kilo lima. "
        "Mike november oscar papa quebec romeo."
    )
    recognizer._cut = lambda: [
        {"filename": "chunk.wav", "start_time": 1000, "end_time": 21000}
    ]
    recognizer._req = lambda _filename: ([], transcript)
    recognizer.signal = lambda **_kwargs: None
    monkeypatch.setitem(_gemini.settings, "min_speech_duration_ms", 1000)
    monkeypatch.setitem(_gemini.settings, "max_speech_duration_s", 6)

    result = recognizer._exec()

    assert len(result) > 1
    assert all(item["end_time"] - item["start_time"] <= 7800 for item in result)
    assert " ".join(item["text"].strip() for item in result) == " ".join(
        transcript.split()
    )
    assert result[0]["start_time"] == 1000
    assert result[-1]["end_time"] == 21000


def test_text_fallback_words_uses_whitespace_tokens_and_proportional_times():
    words = _gemini._text_fallback_words(
        "It costs 3.5 dollars, ok?", 0.0, 4.0, "en"
    )

    assert [word["word"] for word in words] == [
        "It",
        "costs",
        "3.5",
        "dollars,",
        "ok?",
    ]
    assert words == [
        {"word": "It", "start": 0.0, "end": pytest.approx(4.0 * 2 / 21)},
        {
            "word": "costs",
            "start": pytest.approx(4.0 * 2 / 21),
            "end": pytest.approx(4.0 * 7 / 21),
        },
        {
            "word": "3.5",
            "start": pytest.approx(4.0 * 7 / 21),
            "end": pytest.approx(4.0 * 10 / 21),
        },
        {
            "word": "dollars,",
            "start": pytest.approx(4.0 * 10 / 21),
            "end": pytest.approx(4.0 * 18 / 21),
        },
        {
            "word": "ok?",
            "start": pytest.approx(4.0 * 18 / 21),
            "end": 4.0,
        },
    ]


def test_text_fallback_words_uses_characters_for_no_space_language():
    words = _gemini._text_fallback_words("你好。今天", 0.0, 5.0, "zh")

    assert [word["word"] for word in words] == ["你", "好", "。", "今", "天"]
    assert [word["end"] for word in words] == pytest.approx([1, 2, 3, 4, 5])


@pytest.mark.parametrize(
    ("language", "text"),
    [("lo", "ສະບາຍດີ ເພື່ອນ"), ("my", "မင်္ဂလာပါ သူငယ်ချင်း"), ("ko", "안녕하세요 반갑습니다")],
)
def test_text_fallback_words_keeps_lao_burmese_and_korean_words_whole(language, text):
    # one word per character would let a cue start with a vowel or tone mark
    words = _gemini._text_fallback_words(text, 0.0, 5.0, language)

    assert [word["word"] for word in words] == text.split()


def test_text_fallback_words_uses_whitespace_tokens_for_auto_language():
    words = _gemini._text_fallback_words("We saw 1,000 people.", 1.0, 4.0, "auto")

    assert [word["word"] for word in words] == ["We", "saw", "1,000", "people."]
