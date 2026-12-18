import importlib.util
import sys
from pathlib import Path
from unittest.mock import MagicMock, call

import pytest


@pytest.fixture
def fishaudio(monkeypatch):
    for name in (
        "httpx",
        "requests",
        "deepgram",
        "deepgram.core",
        "pydub",
        "videotrans.configure.config",
        "videotrans.configure.excepts",
        "videotrans.process._stt_utils",
        "videotrans.task.taskcfg",
        "videotrans.util._ffmpeg_runner",
        "videotrans.util._ffprobe",
    ):
        monkeypatch.setitem(sys.modules, name, MagicMock())
    base = MagicMock()
    base.BaseRecogn = type("BaseRecogn", (), {})
    monkeypatch.setitem(sys.modules, "videotrans.recognition._base", base)

    path = Path(__file__).resolve().parents[1] / "videotrans/recognition/_fishaudio.py"
    spec = importlib.util.spec_from_file_location("fishaudio_under_test", path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    module.settings = {}
    module.params = {"fishaudio_key": "test-key"}
    return module


@pytest.mark.parametrize("audio_ms, offsets", [(3600001, [0, 3600]), (1000, [0])])
@pytest.mark.parametrize("is_for_clone", [False, True])
def test_chunk_requests_and_timestamps(
    fishaudio, tmp_path, audio_ms, offsets, is_for_clone
):
    recognizer = fishaudio.FishAudioApiRecogn()
    recognizer.audio_file = str(tmp_path / "input.wav")
    recognizer.cache_folder = str(tmp_path / "cache")
    Path(recognizer.cache_folder).mkdir()
    recognizer.detect_language = "en-US"
    recognizer.is_for_clone = is_for_clone
    recognizer._exit = lambda: False
    recognizer.signal = MagicMock()
    converted = Path(recognizer.cache_folder) / "fishaudioapi-tmp.mp3"
    fishaudio.runffmpeg.side_effect = lambda _: converted.write_bytes(b"audio")
    fishaudio.get_audio_time.return_value = audio_ms
    audio = fishaudio.AudioSegment.from_file.return_value
    audio.__getitem__.return_value.export.side_effect = (
        lambda filename, **_: Path(filename).write_bytes(b"chunk")
    )
    handles = []

    def post(url, *, data, files, headers):
        # transcribe-2-pro with speaker markers and event cues off keeps the
        # segment text plain for subtitles
        assert headers["model"] == "transcribe-2-pro"
        assert data["diarize"] is False
        assert data["tag_audio_events"] is False
        handle = files["audio"][1]
        assert not handle.closed
        assert handle.read() == (b"chunk" if len(offsets) > 1 else b"audio")
        handles.append(handle)
        response = MagicMock(status_code=200)
        response.json.return_value = {
            "segments": [{"start": 0.25, "end": 0.75, "text": "Hello"}]
        }
        return response

    fishaudio.requests.post.side_effect = post
    fishaudio.resegment.side_effect = lambda *, texts, **kwargs: texts
    fishaudio.resegment_for_clone.side_effect = lambda *, texts, **kwargs: texts

    result = recognizer._exec()

    assert fishaudio.requests.post.call_count == len(offsets)
    if is_for_clone:
        fishaudio.resegment_for_clone.assert_called_once()
        fishaudio.resegment.assert_not_called()
    else:
        fishaudio.resegment.assert_called_once()
        fishaudio.resegment_for_clone.assert_not_called()
    assert result == [{"text": "", "words": [
        {"start": offset + 0.25, "end": offset + 0.75, "word": "Hello"}
        for offset in offsets
    ]}]
    assert all(handle.closed for handle in handles)
    if len(offsets) > 1:
        assert [handle.name for handle in handles] == [
            f"{recognizer.cache_folder}/fishaudio-{i}.mp3" for i in range(2)
        ]
        assert audio.__getitem__.call_args_list == [
            call(slice(0, 3600000)), call(slice(3600000, None))
        ]
    else:
        assert handles[0].name == str(converted)
        fishaudio.AudioSegment.from_file.assert_not_called()
