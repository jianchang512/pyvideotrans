from unittest.mock import MagicMock, Mock

import pytest

from videotrans.tts._index_emotion import (
    is_role_emotion_role,
    parse_role_emotions,
    set_role_emotion,
)

VECTOR = [0.8, 0, 0, 0, 0, 0, 0, 0]


def test_set_role_emotion_replaces_in_place_and_preserves_other_text():
    text = (
        "# keep exactly\r\n"
        "\r\n"
        "man.wav＝0.1，0，0，0，0，0，0，0；0.2\r\n"
        " woman.wav = 0,0.2,0,0,0,0,0,0   \r\n"
    )

    result = set_role_emotion(text, "man.wav", (VECTOR, 0.7))

    assert result == (
        "# keep exactly\r\n"
        "\r\n"
        "man.wav = 0.8,0,0,0,0,0,0,0 ; 0.7\r\n"
        " woman.wav = 0,0.2,0,0,0,0,0,0   \r\n"
    )
    assert parse_role_emotions(result)["man.wav"] == (VECTOR, 0.7)


def test_set_role_emotion_appends_and_removes_without_touching_other_lines():
    original = "# comment\n\nwoman.wav = 0,0.2,0,0,0,0,0,0"
    added = set_role_emotion(original, "man.wav", (VECTOR, 0.7))
    assert added == original + "\nman.wav = 0.8,0,0,0,0,0,0,0 ; 0.7"
    assert set_role_emotion(added, "man.wav", None) == original + "\n"
    assert set_role_emotion(original, "missing.wav", None) == original


def test_set_role_emotion_preserves_an_explicit_all_zero_override():
    result = set_role_emotion("", "man.wav", ([0] * 8, 0.123456789))
    assert result == "man.wav = 0,0,0,0,0,0,0,0 ; 0.123456789"
    assert parse_role_emotions(result) == {"man.wav": None}


@pytest.mark.parametrize("vector", [VECTOR, [0] * 8])
def test_set_role_emotion_none_weight_writes_inherited_weight(vector):
    result = set_role_emotion("", "man.wav", (vector, None))

    assert result == f"man.wav = {','.join(str(value) for value in vector)}"
    assert ";" not in result
    assert parse_role_emotions(result, 0.23)["man.wav"] == (
        None if not any(vector) else (vector, 0.23)
    )


@pytest.mark.parametrize(
    "role",
    [
        None,
        1,
        "",
        " man.wav",
        "man.wav ",
        "#man.wav",
        "a=b",
        "a＝b",
        "a\nb",
        "a\u2028b",
    ],
)
def test_set_role_emotion_rejects_unrepresentable_roles(role):
    assert not is_role_emotion_role(role)
    with pytest.raises(ValueError, match="role name"):
        set_role_emotion("", role, (VECTOR, 0.7))


@pytest.mark.parametrize(
    "emotion",
    [
        ([0] * 7, 0.5),
        ([0] * 7 + [2], 0.5),
        ([0] * 8, -0.1),
        ([0] * 8, ""),
        ("0,0,0,0,0,0,0,0", 0.5),
    ],
)
def test_set_role_emotion_rejects_invalid_values(emotion):
    with pytest.raises(ValueError):
        set_role_emotion("", "man.wav", emotion)


def test_set_role_emotion_does_not_repair_invalid_existing_text():
    with pytest.raises(ValueError, match="line 1.*exactly 8"):
        set_role_emotion("woman.wav = 0.8,0", "man.wav", (VECTOR, 0.7))


def _real_qt():
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        return None
    return None if isinstance(QApplication, MagicMock) else QApplication


QApplication = _real_qt()


@pytest.fixture(scope="module")
def app():
    if QApplication is None:
        pytest.skip("needs PySide6")
    return QApplication.instance() or QApplication([])


def test_dialog_loads_fallback_and_preserves_untouched_precision(app):
    from videotrans.ui.fn_peiyinrole import IndexRoleEmotionDialog

    text = "man.wav = 0.123456789,0,0,0,0,0,0,0 ; 0.987654321"
    changed = []

    def apply_change(role, emotion):
        changed.append((role, emotion))
        return set_role_emotion(text, role, emotion)

    dialog = IndexRoleEmotionDialog(
        ["man.wav", "woman.wav"],
        "man.wav",
        text,
        0.65,
        apply_change,
        pytest.fail,
    )
    assert dialog.role_combo.currentText() == "man.wav"
    assert dialog.emotion_spins[0].text() == "0.123"
    assert dialog.weight_spin.text() == "0.988"
    dialog.save_button.click()
    assert changed[-1] == (
        "man.wav",
        ([0.123456789, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 0.987654321),
    )

    dialog.role_combo.setCurrentText("woman.wav")
    assert [spin.value() for spin in dialog.emotion_spins] == [0.0] * 8
    assert dialog.weight_spin.value() == 0.65
    assert "global" in dialog.hint.text().lower()
    assert "all-zero" in dialog.hint.toolTip().lower()
    dialog.close()


def test_dialog_all_zero_entry_keeps_untouched_saved_weight(app):
    from videotrans.ui.fn_peiyinrole import IndexRoleEmotionDialog

    text = "man.wav = 0,0,0,0,0,0,0,0 ; 0.123456789"
    changes = []

    def apply_change(role, emotion):
        changes.append((role, emotion))
        return set_role_emotion(text, role, emotion)

    dialog = IndexRoleEmotionDialog(
        ["man.wav"], "man.wav", text, 0.65, apply_change, pytest.fail
    )
    assert dialog.weight_spin.text() == "0.123"
    dialog.save_button.click()
    assert changes == [("man.wav", ([0.0] * 8, 0.123456789))]
    dialog.close()


@pytest.mark.parametrize("vector", [VECTOR, [0] * 8])
def test_dialog_untouched_inherited_weight_stays_inherited(app, vector):
    from videotrans.ui.fn_peiyinrole import IndexRoleEmotionDialog

    text = f"man.wav = {','.join(str(value) for value in vector)}"
    changes = []

    def apply_change(role, emotion):
        changes.append((role, emotion))
        return set_role_emotion(text, role, emotion)

    dialog = IndexRoleEmotionDialog(
        ["man.wav", "new.wav"], "man.wav", text, 0.41, apply_change, pytest.fail
    )
    assert dialog.weight_spin.value() == 0.41
    dialog.save_button.click()
    assert changes[-1] == ("man.wav", (vector, None))

    dialog.role_combo.setCurrentText("new.wav")
    assert dialog.weight_spin.value() == 0.41
    dialog.save_button.click()
    assert changes[-1] == ("new.wav", ([0.0] * 8, None))
    dialog.close()


def test_dialog_save_and_remove_are_explicit(app):
    from videotrans.ui.fn_peiyinrole import IndexRoleEmotionDialog

    current = ""
    changes = []

    def apply_change(role, emotion):
        nonlocal current
        changes.append(emotion)
        current = set_role_emotion(current, role, emotion)
        return current

    dialog = IndexRoleEmotionDialog(
        ["man.wav"], "man.wav", current, 0.4, apply_change, pytest.fail
    )
    dialog.emotion_spins[1].setValue(0.6)
    assert changes == []
    dialog.save_button.click()
    assert parse_role_emotions(current, 0.4) == {
        "man.wav": ([0.0, 0.6, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 0.4)
    }
    dialog.remove_button.click()
    assert current == ""
    dialog.close()


@pytest.mark.parametrize(
    ("text", "change", "expected"),
    [
        (
            "man.wav = 0.1,0,0,0,0,0,0,0",
            ("weight", 0.7),
            "man.wav = 0.1,0.0,0.0,0.0,0.0,0.0,0.0,0.0 ; 0.7",
        ),
        (
            "man.wav = 0.1,0,0,0,0,0,0,0 ; 0.37",
            ("vector", 0.5),
            "man.wav = 0.1,0.5,0.0,0.0,0.0,0.0,0.0,0.0 ; 0.37",
        ),
        (
            "man.wav = 0.1,0,0,0,0,0,0,0",
            ("vector", 0.5),
            "man.wav = 0.1,0.5,0.0,0.0,0.0,0.0,0.0,0.0",
        ),
    ],
)
def test_dialog_save_preserves_weight_explicitness(app, text, change, expected):
    from videotrans.ui.fn_peiyinrole import IndexRoleEmotionDialog

    current = text

    def apply_change(role, emotion):
        nonlocal current
        current = set_role_emotion(current, role, emotion)
        return current

    dialog = IndexRoleEmotionDialog(
        ["man.wav"], "man.wav", current, 0.41, apply_change, pytest.fail
    )
    target, value = change
    if target == "weight":
        dialog.weight_spin.setValue(value)
    else:
        dialog.emotion_spins[1].setValue(value)

    dialog.save_button.click()

    assert current == expected
    dialog.close()


def test_dialog_starts_on_non_first_current_role_with_its_saved_values(app):
    from videotrans.ui.fn_peiyinrole import IndexRoleEmotionDialog

    text = "woman.wav = 0,0.2,0,0,0,0,0,0 ; 0.73"
    dialog = IndexRoleEmotionDialog(
        ["man.wav", "woman.wav"],
        "woman.wav",
        text,
        0.41,
        lambda _role, _emotion: text,
        pytest.fail,
    )

    assert dialog.role_combo.currentText() == "woman.wav"
    assert [spin.value() for spin in dialog.emotion_spins] == [
        0.0,
        0.2,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
    ]
    assert dialog.weight_spin.value() == 0.73
    dialog.close()


def test_dialog_apply_value_error_is_shown_without_changing_state(app):
    from videotrans.ui.fn_peiyinrole import IndexRoleEmotionDialog

    text = "man.wav = 0.1,0,0,0,0,0,0,0 ; 0.37"
    errors = []

    def reject_change(_role, _emotion):
        raise ValueError("invalid role emotion change")

    dialog = IndexRoleEmotionDialog(
        ["man.wav"], "man.wav", text, 0.41, reject_change, errors.append
    )
    dialog.emotion_spins[1].setValue(0.5)
    previous = (
        dialog._text,
        dialog.role_combo.currentText(),
        [spin.value() for spin in dialog.emotion_spins],
        dialog.weight_spin.value(),
    )

    dialog.save_button.click()

    assert errors == ["invalid role emotion change"]
    assert (
        dialog._text,
        dialog.role_combo.currentText(),
        [spin.value() for spin in dialog.emotion_spins],
        dialog.weight_spin.value(),
    ) == previous
    dialog.close()


@pytest.fixture
def multi_role_window(app, monkeypatch, tmp_path):
    from videotrans import tts
    from videotrans.configure.config import app_cfg, params
    from videotrans.task import child_win_sign, dubbing
    from videotrans.task.taskcfg import InputFile
    from videotrans.util import _ffmpeg_misc, help_misc, help_role
    from videotrans.winform.fn_peiyinrole import openwin

    errors = []
    save = Mock()
    monkeypatch.setattr(params, "save", save)
    monkeypatch.setitem(params, "dubb_tts_type", tts.INDEX_TTS)
    monkeypatch.setitem(params, "index_version", 1)
    monkeypatch.setitem(params, "index_emo_weight", 0.65)
    monkeypatch.setitem(params, "index_role_emotions", "")
    for key, value in {
        "dubb_source_language": 0,
        "dubb_role": 0,
        "dubb_out_format": 0,
        "dubb_voice_autorate": False,
        "dubb_save_to_srt": False,
        "dubb_is_cuda": False,
        "dubb_hecheng_rate": 0,
        "dubb_pitch_rate": 0,
        "dubb_volume_rate": 0,
        "dubb_remove_silent_mid": False,
    }.items():
        monkeypatch.setattr(params, key, value, raising=False)
    monkeypatch.setattr(app_cfg, "child_forms", {})
    monkeypatch.setattr(app_cfg, "dubbing_role", dict(app_cfg.dubbing_role))
    monkeypatch.setattr(help_misc, "show_error", errors.append)
    monkeypatch.setattr(
        help_role, "role_menu", lambda tts_type, code: ["No", "man.wav", "clone"]
    )
    monkeypatch.setattr(
        _ffmpeg_misc,
        "format_video",
        lambda *_args: InputFile(
            name=(tmp_path / "demo.srt").as_posix(),
            dirname=tmp_path.as_posix(),
            basename="demo.srt",
            noextname="demo",
            ext=".srt",
            uuid="role-picker-test",
        ),
    )
    monkeypatch.setattr(dubbing, "DubbingSrt", lambda **_kwargs: object())
    monkeypatch.setattr(app_cfg, "dubb_queue", Mock())

    class Signal:
        def connect(self, callback):
            self.callback = callback

    class SignThread:
        def __init__(self, **_kwargs):
            self.uito = Signal()

        def start(self):
            pass

    monkeypatch.setattr(child_win_sign, "SignThread", SignThread)
    window = openwin()
    yield window, errors, save
    window.close()
    window.deleteLater()
    app.processEvents()


def test_multi_role_button_visibility_and_version_default(
    multi_role_window, monkeypatch
):
    from videotrans import tts
    from videotrans.configure.config import params
    from videotrans.ui.fn_peiyinrole import IndexRoleEmotionDialog

    window, errors, save = multi_role_window
    assert not window.index_role_emotion_btn.isHidden()
    window.tts_type.setCurrentIndex(tts.EDGE_TTS)
    assert window.index_role_emotion_btn.isHidden()
    window.tts_type.setCurrentIndex(tts.INDEX_TTS)

    monkeypatch.setitem(params, "index_version", 0)
    window.index_role_emotion_btn.click()
    assert errors[-1] == "Index-TTS V1 does not support emotion settings."
    assert save.call_count == 0

    monkeypatch.delattr(params, "index_version")
    errors.clear()
    monkeypatch.setattr(IndexRoleEmotionDialog, "exec", lambda self: 0)
    deleted = []
    monkeypatch.setattr(
        IndexRoleEmotionDialog, "deleteLater", lambda self: deleted.append(self)
    )
    window.index_role_emotion_btn.click()
    assert window.index_role_emotion_dialog is not None
    assert deleted == [window.index_role_emotion_dialog]
    assert errors == []


def test_picker_filters_unrepresentable_roles(multi_role_window, monkeypatch):
    from videotrans.ui.fn_peiyinrole import IndexRoleEmotionDialog

    window, errors, _save = multi_role_window
    offered = []

    def record_roles(dialog):
        offered.extend(
            dialog.role_combo.itemText(index)
            for index in range(dialog.role_combo.count())
        )
        return 0

    monkeypatch.setattr(IndexRoleEmotionDialog, "exec", record_roles)
    window.hecheng_role.clear()
    window.hecheng_role.addItems(["No", "good.wav", "bad=name.wav", "clone"])
    window.index_role_emotion_btn.click()
    assert offered == ["good.wav"]
    assert errors == []

    offered.clear()
    window.hecheng_role.clear()
    window.hecheng_role.addItems(["No", "bad=name.wav", "clone"])
    window.index_role_emotion_btn.click()
    assert offered == []
    assert errors[-1] == "Please select a valid voice role from the dropdown menu."


def test_multi_role_button_is_disabled_while_openwin_job_runs(multi_role_window):
    from PySide6.QtWidgets import QTableWidgetItem

    window, errors, _save = multi_role_window
    window.srt_path = "demo.srt"
    window.subtitles = [{"text": "Hello"}]
    window.hecheng_role.setCurrentText("man.wav")
    window.subtitle_table.setRowCount(1)
    window.subtitle_table.setItem(0, 3, QTableWidgetItem("man.wav"))
    window.subtitle_table.setItem(0, 5, QTableWidgetItem("Hello"))

    window.hecheng_startbtn.click()

    assert errors == []
    assert not window.index_role_emotion_btn.isEnabled()


def test_picker_save_syncs_cached_editor_equal_to_saved_with_trailing_newline(
    multi_role_window, monkeypatch
):
    from PySide6.QtWidgets import QPlainTextEdit

    from videotrans.configure.config import app_cfg, params
    from videotrans.ui.fn_peiyinrole import IndexRoleEmotionDialog

    window, errors, save = multi_role_window
    monkeypatch.setattr(IndexRoleEmotionDialog, "exec", lambda self: 0)
    monkeypatch.setattr(IndexRoleEmotionDialog, "deleteLater", lambda self: None)

    old_saved = "man.wav = 0.2,0,0,0,0,0,0,0 ; 0.3"
    monkeypatch.setitem(params, "index_role_emotions", old_saved)
    text_box = QPlainTextEdit()
    app_cfg.child_forms["gradiowin"] = type(
        "SettingsWindow", (), {"indextts_role_emotions": text_box}
    )()

    text_box.setPlainText(old_saved + "\n")
    window.index_role_emotion_btn.click()
    dialog = window.index_role_emotion_dialog
    dialog.emotion_spins[1].setValue(0.4)
    dialog.save_button.click()

    expected = set_role_emotion(
        old_saved,
        "man.wav",
        ([0.2, 0.4, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 0.3),
    )
    assert params["index_role_emotions"] == expected
    assert text_box.toPlainText() == expected
    assert errors == []
    save.assert_called_once_with()


def test_picker_rejects_valid_unsaved_cached_editor_text(
    multi_role_window, monkeypatch
):
    from PySide6.QtWidgets import QPlainTextEdit

    from videotrans.configure.config import app_cfg, params
    from videotrans.ui.fn_peiyinrole import IndexRoleEmotionDialog

    window, errors, save = multi_role_window
    exec_dialog = Mock(return_value=0)
    monkeypatch.setattr(IndexRoleEmotionDialog, "exec", exec_dialog)
    old_saved = "man.wav = 0.2,0,0,0,0,0,0,0 ; 0.3"
    unsaved = "# unsaved\n" + old_saved
    monkeypatch.setitem(params, "index_role_emotions", old_saved)
    text_box = QPlainTextEdit(unsaved)
    app_cfg.child_forms["gradiowin"] = type(
        "SettingsWindow", (), {"indextts_role_emotions": text_box}
    )()
    previous_dialog = object()
    window.index_role_emotion_dialog = previous_dialog

    window.index_role_emotion_btn.click()

    assert errors == [
        (
            "The Index-TTS settings window has unsaved role emotion text. "
            "Save or undo it there, then open the picker again."
        )
    ]
    assert window.index_role_emotion_dialog is previous_dialog
    exec_dialog.assert_not_called()
    assert params["index_role_emotions"] == old_saved
    assert text_box.toPlainText() == unsaved
    save.assert_not_called()


def test_picker_rejects_invalid_unsaved_cached_editor_text(
    multi_role_window, monkeypatch
):
    from PySide6.QtWidgets import QPlainTextEdit

    from videotrans.configure.config import app_cfg, params
    from videotrans.ui.fn_peiyinrole import IndexRoleEmotionDialog

    window, errors, save = multi_role_window
    exec_dialog = Mock(return_value=0)
    monkeypatch.setattr(IndexRoleEmotionDialog, "exec", exec_dialog)
    old_saved = "man.wav = 0.2,0,0,0,0,0,0,0 ; 0.3"
    invalid = "broken text"
    monkeypatch.setitem(params, "index_role_emotions", old_saved)
    text_box = QPlainTextEdit(invalid)
    app_cfg.child_forms["gradiowin"] = type(
        "SettingsWindow", (), {"indextts_role_emotions": text_box}
    )()
    previous_dialog = object()
    window.index_role_emotion_dialog = previous_dialog

    window.index_role_emotion_btn.click()

    assert errors == [
        (
            "The Index-TTS settings window has unsaved role emotion text. "
            "Save or undo it there, then open the picker again."
        )
    ]
    assert window.index_role_emotion_dialog is previous_dialog
    exec_dialog.assert_not_called()
    assert params["index_role_emotions"] == old_saved
    assert text_box.toPlainText() == invalid
    save.assert_not_called()


def test_picker_rejects_invalid_saved_role_emotions(
    multi_role_window, monkeypatch
):
    from videotrans.configure.config import app_cfg, params
    from videotrans.ui.fn_peiyinrole import IndexRoleEmotionDialog

    window, errors, save = multi_role_window
    invalid = "broken"
    with pytest.raises(ValueError) as exc_info:
        parse_role_emotions(invalid, 0.65)
    exec_dialog = Mock(return_value=0)
    monkeypatch.setattr(IndexRoleEmotionDialog, "exec", exec_dialog)
    monkeypatch.setitem(params, "index_role_emotions", invalid)
    app_cfg.child_forms.clear()
    previous_dialog = object()
    window.index_role_emotion_dialog = previous_dialog

    window.index_role_emotion_btn.click()

    assert errors == [str(exc_info.value)]
    assert window.index_role_emotion_dialog is previous_dialog
    exec_dialog.assert_not_called()
    save.assert_not_called()


def test_picker_save_works_without_cached_settings_window(
    multi_role_window, monkeypatch
):
    from videotrans.configure.config import app_cfg, params
    from videotrans.ui.fn_peiyinrole import IndexRoleEmotionDialog

    window, errors, save = multi_role_window
    monkeypatch.setattr(IndexRoleEmotionDialog, "exec", lambda self: 0)
    monkeypatch.setattr(IndexRoleEmotionDialog, "deleteLater", lambda self: None)
    old_saved = "man.wav = 0.2,0,0,0,0,0,0,0 ; 0.3"
    monkeypatch.setitem(params, "index_role_emotions", old_saved)
    app_cfg.child_forms.clear()

    window.index_role_emotion_btn.click()
    dialog = window.index_role_emotion_dialog
    dialog.emotion_spins[1].setValue(0.4)
    dialog.save_button.click()

    expected = set_role_emotion(
        old_saved,
        "man.wav",
        ([0.2, 0.4, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 0.3),
    )
    assert params["index_role_emotions"] == expected
    assert errors == []
    save.assert_called_once_with()
