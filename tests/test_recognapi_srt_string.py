"""Custom recognition API (APIRecogn): the documented success response is an SRT string. HTTP is mocked."""
from unittest.mock import MagicMock, patch

from videotrans.recognition import _recognapi
from videotrans.recognition._recognapi import APIRecogn

SRT = "1\n00:00:00,000 --> 00:00:01,500\nHello\n\n2\n00:00:02,000 --> 00:00:03,000\nWorld\n"


def _run(tmp_path, data):
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"RIFF" + bytes(64))
    rec = APIRecogn(detect_language="en", audio_file=str(audio))
    resp = MagicMock(headers={"Content-Type": "application/json"})
    resp.json.return_value = {"code": 0, "data": data}
    with patch.object(_recognapi.requests, "post", return_value=resp), \
            patch.object(APIRecogn, "_exit", return_value=False), \
            patch.object(APIRecogn, "signal") as signal:
        return rec._exec(), signal


def test_srt_string_response(tmp_path):
    res, signal = _run(tmp_path, SRT)
    assert [(it["text"], it["start_time"], it["end_time"]) for it in res] == [
        ("Hello", 0, 1500), ("World", 2000, 3000)]
    signal.assert_any_call(text=SRT, type="replace_subtitle")


def test_list_response(tmp_path):
    data = [{"time": "00:00:00,000 --> 00:00:01,500", "text": "Hello"},
            {"time": "00:00:02,000 --> 00:00:03,000", "text": "World"}]
    res, _ = _run(tmp_path, data)
    assert [(it["text"], it["start_time"], it["end_time"]) for it in res] == [
        ("Hello", 0, 1500), ("World", 2000, 3000)]
