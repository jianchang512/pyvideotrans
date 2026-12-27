import errno
import json
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.fixture
def preset_editor(tmp_path, monkeypatch):
    from PySide6 import QtWidgets

    for name in ("QDialog", "QGraphicsView"):
        if not isinstance(getattr(QtWidgets, name, None), type):
            monkeypatch.setattr(QtWidgets, name, type(name, (), {}), raising=False)

    from videotrans.component import set_ass

    class Settings(dict):
        save = Mock()

    yes, no = 1, 2
    question = Mock(return_value=no)
    get_text = Mock()
    monkeypatch.setattr(set_ass, "PRESET_DIR", str(tmp_path))
    monkeypatch.setattr(set_ass, "PRESET_INI", str(tmp_path / "default.ini"))
    monkeypatch.setattr(set_ass, "settings", Settings())
    monkeypatch.setattr(set_ass, "QInputDialog", SimpleNamespace(getText=get_text))
    monkeypatch.setattr(
        set_ass, "QMessageBox",
        SimpleNamespace(question=question, StandardButton=SimpleNamespace(Yes=yes, No=no)),
        raising=False,
    )
    monkeypatch.setattr(set_ass, "tr", lambda key, *args: (key, *args))

    for filename, contents in {
        "Current.json": '{"Fontsize": 30}',
        "Existing.json": '{"Fontsize": 24}',
        "Wide_Style.json": '{"Fontsize": 18}',
        "default.ini": "Current",
    }.items():
        (tmp_path / filename).write_text(contents, encoding="utf-8")

    editor = SimpleNamespace(
        current_preset="Current",
        _add_preset_to_combo=Mock(),
        get_current_style=Mock(return_value={"Fontsize": 48}),
        cjk_len=Mock(),
        other_len=Mock(),
    )
    editor.save_settings = partial(set_ass.SET_ASS.save_settings, editor)
    editor.save_as_preset = partial(set_ass.SET_ASS.save_as_preset, editor)
    return editor, get_text, question, yes, no


@pytest.mark.parametrize(
    ("entered", "accepted", "collision"),
    [
        ("Existing", True, "Existing"),
        ("  Existing  ", True, "Existing"),
        ("Wide/Style", True, "Wide_Style"),
        ("Existing", False, None),
        ("   ", True, None),
    ],
    ids=["decline", "trimmed-collision", "sanitized-collision", "cancelled", "blank"],
)
def test_save_as_leaves_presets_unchanged(preset_editor, tmp_path, entered, accepted, collision):
    editor, get_text, question, yes, no = preset_editor
    get_text.return_value = entered, accepted
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}

    editor.save_as_preset()

    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == before
    assert editor.current_preset == "Current"
    editor._add_preset_to_combo.assert_not_called()
    editor.get_current_style.assert_not_called()
    if collision:
        question.assert_called_once_with(
            editor, ("save_as",), ("overwrite_preset_confirm", collision), yes | no, no,
        )
    else:
        question.assert_not_called()


@pytest.mark.parametrize(
    ("entered", "target", "prompt"),
    [
        ("Existing", "Existing", True),
        ("Fresh", "Fresh", False),
        ("Current", "Current", False),
        ("  字幕  ", "字幕", False),
    ],
    ids=["confirm", "new", "same", "unicode"],
)
def test_save_as_writes_selected_preset(preset_editor, tmp_path, entered, target, prompt):
    editor, get_text, question, yes, no = preset_editor
    get_text.return_value = entered, True
    question.return_value = yes

    editor.save_as_preset()

    assert json.loads((tmp_path / f"{target}.json").read_text(encoding="utf-8")) == {"Fontsize": 48}
    assert (tmp_path / "default.ini").read_text(encoding="utf-8") == target
    assert editor.current_preset == target
    editor._add_preset_to_combo.assert_called_once_with(target)
    if prompt:
        question.assert_called_once_with(
            editor, ("save_as",), ("overwrite_preset_confirm", target), yes | no, no,
        )
    else:
        question.assert_not_called()


def test_save_as_confirms_case_only_path_collision(preset_editor, tmp_path, monkeypatch):
    editor, get_text, question, yes, no = preset_editor
    get_text.return_value = "current", True
    target = tmp_path / "current.json"
    original_exists = Path.exists

    # Emulate the case-insensitive lookup if the test runs on a case-sensitive volume.
    if not target.exists():
        monkeypatch.setattr(Path, "exists", lambda path: path == target or original_exists(path))
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}

    editor.save_as_preset()

    question.assert_called_once_with(
        editor, ("save_as",), ("overwrite_preset_confirm", "current"), yes | no, no,
    )
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == before
    assert editor.current_preset == "Current"
    editor._add_preset_to_combo.assert_not_called()


def test_save_as_continues_when_path_check_raises(preset_editor, tmp_path, monkeypatch):
    editor, get_text, question, _, _ = preset_editor
    get_text.return_value = "Fresh", True
    target = tmp_path / "Fresh.json"
    original_exists = Path.exists

    def exists(path):
        if path == target:
            raise OSError(errno.ENAMETOOLONG, "File name too long")
        return original_exists(path)

    monkeypatch.setattr(Path, "exists", exists)

    editor.save_as_preset()

    question.assert_not_called()
    editor.get_current_style.assert_called_once_with()
    assert json.loads(target.read_text(encoding="utf-8")) == {"Fontsize": 48}
    assert (tmp_path / "default.ini").read_text(encoding="utf-8") == "Fresh"
    assert editor.current_preset == "Fresh"
    editor._add_preset_to_combo.assert_called_once_with("Fresh")
