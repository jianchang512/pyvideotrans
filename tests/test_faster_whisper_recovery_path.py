"""Local recognitions run in a worker process, which saves the result in `out_json`."""
import json
import time
import wave
from pathlib import Path

import pytest

from videotrans import get_class, recognition
from videotrans.configure.base import BaseCon
from videotrans.configure.config import app_cfg
from videotrans.configure.excepts import VideoTransError
from videotrans.process.signelobj import GlobalProcessManager
from videotrans.recognition import _funasr
from videotrans.recognition._base import BaseRecogn

DONE = (True, None)
OUT_OF_MEMORY = (False, "CUDA failed with error out of memory")

every_local_channel = pytest.mark.parametrize(
    "channel, model",
    [
        pytest.param(recognition.FASTER_WHISPER, "tiny", id="faster-whisper"),
        pytest.param(recognition.OPENAI_WHISPER, "tiny", id="openai-whisper"),
        pytest.param(recognition.QWENASR, "0.6B", id="qwen-asr"),
        pytest.param(recognition.FUNASR_CN, "paraformer-zh", id="funasr"),
        pytest.param(recognition.MOSS_DIARIZE, None, id="moss"),
        pytest.param(recognition.HUGGINGFACE_ASR, "openai/whisper-tiny", id="huggingface"),
        pytest.param(recognition.VIBEVOICE_ASR, None, id="vibevoice"),
    ],
)


class Worker:
    """Stands in for the worker process and for the clock.

    Each run is (seconds it takes, text it saves, what it returns). A process
    that crashes returns nothing (None), and the program isn't told about it.
    """

    def __init__(self):
        self.now = time.time()
        self.runs = []
        self.files = []

    def sleep(self, seconds):
        self.now += seconds

    def submit(self, callback, **kwargs):
        seconds, self.text, self.answer = self.runs.pop(0)
        self.end = self.now + seconds
        self.files.append(kwargs["out_json"])
        return self

    def done(self):
        assert self.now < self.end + 300, "waits forever"
        if self.now < self.end:
            return False
        if self.text:
            Path(self.files[-1]).write_text(json.dumps([{"text": self.text}]), encoding="utf-8")
        return self.answer is not None

    def result(self, timeout=None):
        return self.answer


@pytest.fixture
def worker(monkeypatch, tmp_path):
    with wave.open(str(tmp_path / "audio.wav"), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(16000)
        f.writeframes(bytes(32000))

    worker = Worker()
    monkeypatch.setattr(time, "time", lambda: worker.now)
    monkeypatch.setattr(time, "sleep", worker.sleep)
    monkeypatch.setattr(GlobalProcessManager, "submit_task_cpu", worker.submit)
    monkeypatch.setattr(BaseCon, "_signal_of_process", lambda *args: None)
    monkeypatch.setattr(BaseRecogn, "cut_audio", lambda self: [])
    monkeypatch.setattr(_funasr, "check_and_down_ms", lambda **kwargs: None)
    # print progress messages instead of sending them to the GUI
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    return worker


def _recognize(folder, channel, model):
    recognizer = get_class(channel, "recognition", recognition.ID_NAME_DICT)(
        recogn_type=channel,
        model_name=model,
        detect_language="zh",
        audio_file=str(folder / "audio.wav"),
        cache_folder=folder.as_posix(),
    )
    return [it["text"] for it in recognizer._exec()]


@every_local_channel
def test_saved_result_is_used_when_the_process_crashes(worker, tmp_path, channel, model):
    worker.runs = [(10, "Hello", None)]

    assert _recognize(tmp_path, channel, model) == ["Hello"]
    assert worker.now < worker.end + 60


@every_local_channel
def test_result_of_an_earlier_recognition_is_not_used(worker, tmp_path, channel, model):
    # The second recognition of a dubbed video, or the same video started again.
    # 60 seconds are longer than the program waits once a result is saved.
    worker.runs = [(10, "Hello", DONE), (60, "Hello there", DONE), (10, None, OUT_OF_MEMORY)]

    assert _recognize(tmp_path, channel, model) == ["Hello"]
    assert _recognize(tmp_path, channel, model) == ["Hello there"]
    with pytest.raises(VideoTransError, match="out of memory"):
        _recognize(tmp_path, channel, model)
    # "Stop" doesn't end the process, it can save its result while the next one runs
    assert len(set(worker.files)) == 3
