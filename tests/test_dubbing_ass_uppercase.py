import importlib
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from PySide6 import QtWidgets

from videotrans.component import component

FILES = [
    "Episode01.ASS",
    "Episode02.Ass",
    "Episode03.ass",
    "notes.srt",
    "notes.SRT",
    "notes.txt",
]


@pytest.fixture
def real_component():
    if not isinstance(component.PeiyinDropButton, MagicMock):
        yield component
        return
    # PySide6 is mocked by conftest: rebuild the module on a plain base class,
    # then rebuild it again on the mock so other tests see the original module.
    original = QtWidgets.QPushButton
    QtWidgets.QPushButton = type("QPushButton", (), {})
    try:
        yield importlib.reload(component)
    finally:
        QtWidgets.QPushButton = original
        importlib.reload(component)


def test_peiyin_drop_button_converts_ass_case_insensitively(real_component, monkeypatch, tmp_path):
    module = real_component
    paths = [(tmp_path / name).as_posix() for name in FILES]
    monkeypatch.setattr(
        module.QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: (paths, ""),
    )
    monkeypatch.setitem(module.params, "last_opendir", tmp_path.as_posix())
    converted = []
    monkeypatch.setattr(module, "ass_to_srt", lambda src, dst: converted.append((src, dst)))
    shown = []
    button = SimpleNamespace(setText=shown.append)

    module.PeiyinDropButton.get_file(button)

    expected_ass = [(path, path[:-4] + "-from-ass.srt") for path in paths[:3]]
    assert converted == expected_ass
    assert button.filelist == [dst for _, dst in expected_ass] + paths[3:]
    assert shown == ["6 files \n" + "\n".join(FILES)]
