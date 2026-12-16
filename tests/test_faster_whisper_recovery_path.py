import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from videotrans.configure.excepts import SttTimeoutError
from videotrans.recognition import _whisper
from videotrans.recognition._whisper import FasterAll


class FrozenDateTime(datetime.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 8, 12, 34, 56, tzinfo=tz)


def _recognizer(task_uuid):
    recognizer = FasterAll(detect_language="en", model_name="tiny")
    recognizer.uuid = task_uuid
    return recognizer


def _patch_faster_dependencies(monkeypatch, tmp_path):
    monkeypatch.setattr(_whisper, "TEMP_ROOT", str(tmp_path))
    monkeypatch.setattr(
        _whisper, "datetime", SimpleNamespace(datetime=FrozenDateTime)
    )
    monkeypatch.setattr(_whisper, "whisper_device", lambda **kwargs: "cpu")
    monkeypatch.setattr(FasterAll, "signal", lambda *args, **kwargs: None)


def test_recovery_paths_are_unique_within_same_second(monkeypatch, tmp_path):
    _patch_faster_dependencies(monkeypatch, tmp_path)
    recovery_paths = []

    def capture_path(self, **kwargs):
        recovery_paths.append(kwargs["kwargs"]["subtitle_srt"])
        return []

    monkeypatch.setattr(FasterAll, "_new_process", capture_path)

    _recognizer("video-one")._faster(audio_duration=1000)
    _recognizer("video-two")._faster(audio_duration=1000)
    _recognizer(None)._faster(audio_duration=1000)

    assert len(set(recovery_paths)) == 3
    assert all(Path(path).parent == tmp_path for path in recovery_paths)
    assert "faster-task-" in Path(recovery_paths[2]).name


def test_timeout_does_not_return_another_tasks_recovery(monkeypatch, tmp_path):
    _patch_faster_dependencies(monkeypatch, tmp_path)
    recovery_paths = []
    calls = 0

    def write_first_then_timeout(self, **kwargs):
        nonlocal calls
        calls += 1
        recovery_path = Path(kwargs["kwargs"]["subtitle_srt"])
        recovery_paths.append(recovery_path)
        if calls == 1:
            recovery_path.write_text(
                "1\n00:00:00,000 --> 00:00:01,000\nvideo one\n",
                encoding="utf-8",
            )
            raise SttTimeoutError("first timed out")
        raise SttTimeoutError("timed out")

    monkeypatch.setattr(FasterAll, "_new_process", write_first_then_timeout)

    subtitles = _recognizer("same-video")._faster(audio_duration=1000)
    with pytest.raises(SttTimeoutError, match="timed out"):
        _recognizer("same-video")._faster(audio_duration=1000)

    assert recovery_paths[0] != recovery_paths[1]
    assert subtitles[0].text == "video one"
    assert all(not path.exists() for path in recovery_paths)


def test_recovery_file_is_removed_after_normal_return(monkeypatch, tmp_path):
    _patch_faster_dependencies(monkeypatch, tmp_path)
    recovery_paths = []
    expected = []

    def write_recovery_then_return(self, **kwargs):
        recovery_path = Path(kwargs["kwargs"]["subtitle_srt"])
        recovery_paths.append(recovery_path)
        recovery_path.write_text("partial output", encoding="utf-8")
        return expected

    monkeypatch.setattr(FasterAll, "_new_process", write_recovery_then_return)

    assert _recognizer("video-one")._faster(audio_duration=1000) is expected
    assert not recovery_paths[0].exists()
