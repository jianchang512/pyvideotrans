import importlib
import importlib.util
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from PySide6 import QtWidgets
from PySide6.QtWidgets import QApplication

from videotrans import winform
from videotrans.winform import fn_fanyisrt

app = QApplication.instance() or QApplication([])


class SaveDialog:
    AcceptSave = object()
    selected = ()

    def setWindowTitle(self, title):
        pass

    def setNameFilters(self, filters):
        pass

    def setAcceptMode(self, mode):
        pass

    def exec_(self):
        pass

    def selectedFiles(self):
        return self.selected


def _export_subtitle(monkeypatch, selected):
    win = MagicMock()
    win.fanyi_targettext.toPlainText.return_value = "translated subtitle"
    monkeypatch.setattr(winform, "get_cls", lambda name: lambda: win)
    SaveDialog.selected = selected
    monkeypatch.setattr(QtWidgets, "QFileDialog", SaveDialog)

    fn_fanyisrt.openwin()
    export_srt = win.exportsrt.clicked.connect.call_args.args[0]
    export_srt()


@pytest.mark.parametrize(
    ("selected_name", "saved_name"),
    [
        ("out.SRT", "out.srt"),
        ("out.Srt", "out.srt"),
        ("out.TXT", "out.srt"),
        ("out.srt", "out.srt"),
        ("out", "out.srt"),
        ("archive.srt.txt", "archive.srt.srt"),
        ("folder.with.dots/out.SRT", "folder.with.dots/out.srt"),
        ("字幕.SRT", "字幕.srt"),
    ],
)
def test_translate_subtitles_save_extension_case_insensitive(
    monkeypatch, tmp_path, selected_name, saved_name
):
    selected = tmp_path / selected_name
    selected.parent.mkdir(parents=True, exist_ok=True)

    _export_subtitle(monkeypatch, [selected.as_posix()])

    assert (tmp_path / saved_name).read_text(encoding="utf-8") == "translated subtitle"


def test_translate_subtitles_empty_selection_does_not_save(monkeypatch, tmp_path):
    _export_subtitle(monkeypatch, [])

    assert list(tmp_path.iterdir()) == []


@pytest.fixture
def realtime_stt(monkeypatch):
    # the speech recognition and the microphone, which the window imports and
    # these tests don't use (same as tests/test_realtime_stt_open_dir.py)
    for name in ("onnxruntime", "sherpa_onnx", "sounddevice"):
        if importlib.util.find_spec(name) is None:
            monkeypatch.setitem(sys.modules, name, MagicMock())
    return importlib.import_module("videotrans.component.realtime_stt")


@pytest.mark.parametrize(
    ("selected_name", "saved_name"),
    [
        ("notes.TXT", "notes.TXT"),
        ("notes.txt", "notes.txt"),
        ("notes", "notes.txt"),
    ],
)
def test_realtime_stt_save_extension_case_insensitive(
    realtime_stt, monkeypatch, tmp_path, selected_name, saved_name
):
    selected = tmp_path / selected_name
    dialog = SimpleNamespace(
        getSaveFileName=lambda *args, **kwargs: (selected.as_posix(), "")
    )
    monkeypatch.setattr(realtime_stt, "QFileDialog", dialog)
    window = SimpleNamespace(
        textedit=SimpleNamespace(toPlainText=lambda: "recognized text")
    )

    realtime_stt.REALTIME_STT.export_txt(window)

    assert (tmp_path / saved_name).read_text(encoding="utf-8") == "recognized text"
