import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.fixture
def run_alignment(monkeypatch, tmp_path):
    # Initialize the package before replacing config so it keeps its real logger.
    importlib.import_module("videotrans")

    config = SimpleNamespace(
        ROOT_DIR=tmp_path,
        TEMP_DIR=tmp_path,
        settings={},
        defaulelang="en_US",
        tr=lambda key, *args: key,
        app_cfg=None,
        logger=Mock(),
    )
    dependencies = {
        "videotrans.configure.config": config,
        "videotrans.ui._bottom_btn": SimpleNamespace(
            _Bottom_btn_layout=type("BottomLayout", (), {})
        ),
        "videotrans.util._ffmpeg_audio": SimpleNamespace(conver_to_16k=Mock()),
        "videotrans.util.help_down": SimpleNamespace(check_and_down_hf=Mock()),
    }
    for name, stub in dependencies.items():
        monkeypatch.setitem(sys.modules, name, stub)

    path = Path(__file__).resolve().parents[1] / "videotrans/component/textmatching.py"
    spec = importlib.util.spec_from_file_location("textmatching_under_test", path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "config", config)

    class Worker(module.AlignmentWorker):
        log_signal = Mock()
        error_signal = Mock()
        finished_signal = Mock()

    def run(words):
        model = Mock()
        segment = SimpleNamespace(text="Hello", words=words)
        model.transcribe.return_value = iter([segment]), None
        monkeypatch.setitem(
            sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=Mock(return_value=model))
        )
        worker = Worker("input.wav", "Hello.", "tiny", "cpu", "float32")
        worker.run()
        return worker

    return run


@pytest.mark.parametrize("words", [[], None], ids=["empty-list", "none"])
def test_alignment_reports_error_without_word_timestamps(run_alignment, words):
    worker = run_alignment(words)

    worker.finished_signal.emit.assert_not_called()
    worker.error_signal.emit.assert_called_once_with("msg_no_alignment_cues")


def test_alignment_finishes_with_timed_cue(run_alignment):
    worker = run_alignment([SimpleNamespace(word="Hello", start=0.5, end=1.5)])

    worker.error_signal.emit.assert_not_called()
    worker.finished_signal.emit.assert_called_once_with(
        "1\n00:00:00,500 --> 00:00:01,500\nHello.\n"
    )
