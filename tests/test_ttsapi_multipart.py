import sys
from unittest.mock import MagicMock, Mock, patch

import pytest
import requests
import tenacity

try:
    import gradio_client
except ImportError:
    sys.modules["gradio_client"] = MagicMock()

if isinstance(tenacity.retry, Mock):
    # conftest mocks tenacity when it is unavailable; keep _run callable.
    with patch.object(tenacity, "retry", lambda **kwargs: lambda func: func):
        from videotrans.tts import _ttsapi
else:
    from videotrans.tts import _ttsapi


@pytest.mark.parametrize("with_ref_wav", [True, False])
def test_run_request_content_type(monkeypatch, tmp_path, with_ref_wav):
    tts = object.__new__(_ttsapi.TTSAPI)
    tts.api_url = "http://tts.example.test"
    tts.language = "en-US"
    tts.speed = 1.0
    tts.roledict = {"test-voice": {}}

    ref_wav = tmp_path / "reference.wav"
    ref_wav.write_bytes(b"reference audio")
    monkeypatch.setattr(
        tts, "get_ref_wav", lambda item: (str(ref_wav) if with_ref_wav else None, "reference text")
    )
    monkeypatch.setattr(_ttsapi, "ROOT_DIR", str(tmp_path))
    monkeypatch.setattr(_ttsapi, "params", {"ttsapi_extra": "test-extra"})
    monkeypatch.setattr(_ttsapi, "vail_file", lambda filename: False)

    prepared = []

    def post(url, **kwargs):
        # Prepare while the reference file is still open; no request is sent.
        prepared.append(requests.Request(
            "POST", url, data=kwargs["data"], headers=kwargs["headers"],
            files=kwargs.get("files"),
        ).prepare())
        return Mock(status_code=200, json=Mock(return_value={"code": 1, "msg": "test response"}))

    mock_post = Mock(side_effect=post)
    monkeypatch.setattr(_ttsapi.requests, "post", mock_post)
    data_item = {"text": "Hello", "role": "test-voice", "filename": str(tmp_path / "output.wav")}

    run = getattr(_ttsapi.TTSAPI._run, "__wrapped__", _ttsapi.TTSAPI._run)
    assert run(tts, data_item) == "TTS-API:test response"

    mock_post.assert_called_once()
    kwargs = mock_post.call_args.kwargs
    content_type = prepared[0].headers["Content-Type"]
    assert "User-Agent" in kwargs["headers"]
    if with_ref_wav:
        assert "file" in kwargs["files"]
        assert kwargs["headers"].get("Content-Type") != "application/x-www-form-urlencoded"
        assert content_type.startswith("multipart/form-data; boundary=")
        assert b"reference audio" in prepared[0].body
        assert b'name="text"' in prepared[0].body
    else:
        assert "files" not in kwargs
        assert kwargs["headers"]["Content-Type"] == "application/x-www-form-urlencoded"
        assert content_type == "application/x-www-form-urlencoded"
