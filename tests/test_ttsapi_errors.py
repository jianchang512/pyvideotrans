import concurrent.futures
import importlib
import importlib.util
import sys
import types
from unittest.mock import MagicMock

import pytest

API_URL = "http://tts.example.test"
DATA_ITEM = {"text": "Hello", "filename": "output.wav"}


@pytest.fixture
def ttsapi_module(monkeypatch):
    # gradio_client is optional here; stub it only for this test and import a
    # fresh _ttsapi, then drop that copy so no stub stays bound afterwards.
    import videotrans.tts as tts_package

    name = "videotrans.tts._ttsapi"
    if "gradio_client" not in sys.modules and importlib.util.find_spec("gradio_client") is None:
        stub = types.ModuleType("gradio_client")
        stub.Client = MagicMock()
        stub.handle_file = MagicMock()
        monkeypatch.setitem(sys.modules, "gradio_client", stub)
    saved_module = sys.modules.pop(name, None)
    saved_attr = tts_package.__dict__.pop("_ttsapi", None)
    try:
        yield importlib.import_module(name)
    finally:
        sys.modules.pop(name, None)
        tts_package.__dict__.pop("_ttsapi", None)
        if saved_module is not None:
            sys.modules[name] = saved_module
        if saved_attr is not None:
            tts_package._ttsapi = saved_attr


def _tts_with_predict_error(monkeypatch, ttsapi_module, error):
    tts = object.__new__(ttsapi_module.TTSAPI)
    tts.api_url = API_URL
    tts._exit = lambda: False
    client = MagicMock()
    client.predict.side_effect = error
    tts.get_thread_client = lambda: client
    monkeypatch.setattr(ttsapi_module, "vail_file", lambda filename: False)
    return tts


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        pytest.param("backend failed", "backend failed", id="backend-message"),
        pytest.param("", "", id="empty-message"),
        pytest.param("后端失败 🚫", "后端失败 🚫", id="unicode-message"),
    ],
)
def test_send_returns_backend_runtime_error(
    monkeypatch, ttsapi_module, message, expected
):
    tts = _tts_with_predict_error(monkeypatch, ttsapi_module, RuntimeError(message))

    result = tts._send([], DATA_ITEM)

    assert result == f"{API_URL} \n{expected}"


def test_send_cancelled_error_path_is_unchanged(monkeypatch, ttsapi_module):
    tts = _tts_with_predict_error(
        monkeypatch,
        ttsapi_module,
        concurrent.futures.CancelledError("cancelled"),
    )

    result = tts._send([], DATA_ITEM)

    assert result == f"cancelled\nself.api_url='{API_URL}'"
