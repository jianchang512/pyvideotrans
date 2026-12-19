import importlib
import importlib.util
import sys
import types
from pathlib import Path
from unittest.mock import Mock

import pytest

DATA_ITEM = {"text": "Hello world", "filename": "output.wav"}


@pytest.fixture
def ttsapi_module(monkeypatch):
    import videotrans.tts as tts_package

    name = "videotrans.tts._ttsapi"
    if "gradio_client" not in sys.modules and importlib.util.find_spec("gradio_client") is None:
        stub = types.ModuleType("gradio_client")
        stub.Client = Mock()
        stub.handle_file = Mock()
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


def _make_tts(monkeypatch, ttsapi_module, tmp_path):
    tts = object.__new__(ttsapi_module.TTSAPI)
    tts.api_url = "http://tts.example.test"
    tts.roledict = {}
    tts._exit = lambda: False
    client = Mock()
    client.predict.return_value = str(tmp_path / "missing.wav")
    tts.get_thread_client = lambda: client
    monkeypatch.setattr(ttsapi_module, "vail_file", lambda filename: False)
    return tts, client


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("endpoint", "https://tts.example.test/infer?voice=alice&format=wav"),
        ("token", "YWJjZA=="),
        ("prompt", "pronounce a=b literally"),
    ],
    ids=["query-url", "padded-token", "instruction"],
)
def test_send_preserves_equals_in_gradio_parameter_value(
    monkeypatch, ttsapi_module, tmp_path, key, value
):
    tts, client = _make_tts(monkeypatch, ttsapi_module, tmp_path)

    tts._send([f"{key}={value}"], DATA_ITEM)

    client.predict.assert_called_once_with(**{key: value})


def test_send_keeps_existing_gradio_parameter_conversions(
    monkeypatch, ttsapi_module, tmp_path
):
    tts, client = _make_tts(monkeypatch, ttsapi_module, tmp_path)

    tts._send(
        [
            "text=tts_text",
            "audio=tts_audio",
            "reference_text=tts_audio_text",
            "enabled=true",
            "disabled=false",
            "count=12",
            "ratio=.5",
            "empty=",
            "ignored=none",
            "malformed",
        ],
        DATA_ITEM,
    )

    client.predict.assert_called_once_with(
        text="Hello world",
        enabled=True,
        disabled=False,
        count=12,
        ratio=0.5,
        empty="",
    )


@pytest.mark.parametrize(
    ("value", "expected", "expected_type"),
    [
        ("-1", -1, int),
        ("-0.5", -0.5, float),
        ("+2", 2, int),
        ("-.5", -0.5, float),
        ("+.5", 0.5, float),
        ("-1,", -1, int),
        ("-", "-", str),
        ("--1", "--1", str),
        ("-1a", "-1a", str),
        ("12", 12, int),
        (".5", 0.5, float),
    ],
)
def test_send_converts_only_supported_numeric_gradio_parameters(
    monkeypatch, ttsapi_module, tmp_path, value, expected, expected_type
):
    tts, client = _make_tts(monkeypatch, ttsapi_module, tmp_path)

    tts._send([f"value={value}"], DATA_ITEM)

    actual = client.predict.call_args.kwargs["value"]
    assert actual == expected
    assert type(actual) is expected_type


def test_send_keeps_reference_parameter_conversions(
    monkeypatch, ttsapi_module, tmp_path
):
    tts, client = _make_tts(monkeypatch, ttsapi_module, tmp_path)
    monkeypatch.setattr(ttsapi_module, "handle_file", lambda path: f"file:{path}")

    tts._send(
        ["audio=tts_audio", "reference_text=tts_audio_text"],
        DATA_ITEM,
        ref_wav="reference.wav",
        ref_text="Reference transcript",
    )

    client.predict.assert_called_once_with(
        audio="file:reference.wav",
        reference_text="Reference transcript",
    )


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        (" seed = -1 ", {"seed": -1}),
        (" speed = 1.0 ", {"speed": 1.0}),
        (" label = Voice A ", {"label": "Voice A"}),
        (" enabled = true ", {"enabled": True}),
        (" count = 2 ", {"count": 2}),
        (" text = tts_text ", {"text": "Hello world"}),
        (" equals = left=right ", {"equals": "left=right"}),
    ],
)
def test_send_trims_hand_edited_keys_and_values(
    monkeypatch, ttsapi_module, tmp_path, line, expected
):
    tts, client = _make_tts(monkeypatch, ttsapi_module, tmp_path)

    tts._send([line], DATA_ITEM)

    client.predict.assert_called_once_with(**expected)


def test_run_accepts_notepad_utf8_bom_in_first_key(
    monkeypatch, ttsapi_module, tmp_path
):
    tts, client = _make_tts(monkeypatch, ttsapi_module, tmp_path)
    config = Path(tmp_path, "gradio_api.txt")
    config.write_text("\ufeffspeed = 1.0\n", encoding="utf-8")
    monkeypatch.setattr(ttsapi_module, "ROOT_DIR", str(tmp_path))

    tts._run({"text": "Hello", "filename": "unused.wav", "role": "voice"})

    client.predict.assert_called_once_with(speed=1.0)
