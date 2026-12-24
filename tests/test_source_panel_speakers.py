import json
import sys
from functools import partial
from itertools import zip_longest
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from videotrans.configure.config import app_cfg, settings
from videotrans.mainwin._actions_task import WinActionTaskMixin
from videotrans.task import only_one
from videotrans.task.taskcfg import InputFile, SignMsg
from videotrans.util.help_srt import get_subtitle_from_srt

# (time, text, speaker) of each recognized line
LINES = [
    ("00:00:01,000 --> 00:00:02,500", "Welcome to the show.", "spk0"),
    ("00:00:02,800 --> 00:00:03,400", "Thank you.", "spk1"),
    ("00:00:03,600 --> 00:00:04,300", "Uh, so...", "spk0"),
    ("00:00:04,500 --> 00:00:06,000", "How did it all start?", "spk0"),
    ("00:00:06,400 --> 00:00:08,000", "With a borrowed camera.", "spk1"),
    ("00:00:08,200 --> 00:00:08,700", "Really?", "spk0"),
    ("00:00:09,000 --> 00:00:10,500", "Yes, from my uncle.", "spk1"),
]
TRANSLATION = [
    "Bienvenido al programa.",
    "Gracias.",
    "Eh, bueno...",
    "¿Cómo empezó todo?",
    "Con una cámara prestada.",
    "¿De verdad?",
    "Sí, de mi tío.",
]


@pytest.fixture
def recogn_panel(monkeypatch):
    """The module of the panel for the recognized subtitles"""
    import PySide6

    if isinstance(PySide6, MagicMock):
        # conftest.py's stand-in for PySide6 has no QtMultimedia, and its QDialog
        # can't be a base class
        widgets = MagicMock()
        widgets.QDialog = type("QDialog", (), {})
        monkeypatch.setitem(sys.modules, "PySide6.QtWidgets", widgets)
        for name in ("PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets"):
            monkeypatch.setitem(sys.modules, name, MagicMock())
    from videotrans.component import onlyone_set_recogn

    return onlyone_set_recogn


@pytest.fixture(autouse=True)
def _app(monkeypatch, tmp_path):
    # what the task sets in app_cfg is undone after the test
    monkeypatch.setattr(app_cfg, "__dict__", dict(vars(app_cfg)))
    # the panels open only with a countdown
    monkeypatch.setattr(settings, "countdown_sec", 30)
    # the task deletes the files of the last re-dub
    for name in ("REDUBB_QUEUE_FILE", "REDUBB_STATUS_FILE"):
        monkeypatch.setattr(only_one, name, (tmp_path / name).as_posix())
    # stands in for the stages, the speech and the speakers are already recognized
    task = partial(
        MagicMock, should_trans=False, should_dubbing=False, should_recogn2=False
    )
    monkeypatch.setattr(only_one, "TransCreate", task)


def _delete_in_panel(monkeypatch, recogn_panel, deleted):
    """The user clears the text of these lines and clicks "Save Changes & Proceed" """
    save_and_close = recogn_panel.EditRecognResultDialog.save_and_close

    def open_panel(parent, **kwargs):
        rows = get_subtitle_from_srt(app_cfg.onlyone_source_sub)

        def item(row, column):
            it = rows[row]
            text = "" if it["line"] in deleted else it["text"]
            cells = {2: it["start_time"] / 1000, 3: it["end_time"] / 1000, 5: text}
            return SimpleNamespace(text=lambda: str(cells[column]))

        panel = MagicMock(
            source_sub=app_cfg.onlyone_source_sub,
            display_data=rows,
            table=SimpleNamespace(item=item),
            **kwargs,
        )
        panel.exec.side_effect = lambda: save_and_close(panel) or True
        return panel

    monkeypatch.setattr(recogn_panel, "EditRecognResultDialog", open_panel)


def _translate(source_sub, cache_folder):
    """Runs the task of a single video, with the main window handling its messages"""
    window = MagicMock(obj_list=[{"uuid": "talk"}], edit_action="edit_subtitle_source")
    window.set_djs_timeout = lambda: app_cfg.set_countdown(-1)

    def post(text="", type="logs"):
        msg = SignMsg(type=type, text=text)
        WinActionTaskMixin.update_data(window, "talk", msg)

    worker = SimpleNamespace(
        file=InputFile(name="talk.mp4", uuid="talk"),
        cfg={
            "source_sub": source_sub.as_posix(),
            "cache_folder": cache_folder.as_posix(),
        },
        _exit=lambda: False,
        _post=post,
    )
    only_one.Worker.run(worker)


def _write_srt(path, texts):
    path.write_text(
        "\n".join(
            f"{i}\n{time}\n{text}\n"
            for i, ((time, _, _), text) in enumerate(zip(LINES, texts), 1)
        ),
        encoding="utf-8",
    )
    return path


def _recognized(out, cache):
    """The files of the recognized subtitles and their speakers"""
    for folder in (out, cache):
        # subtitles imported with speaker tags have a speaker.json in the output
        # folder too, which is used when the video is translated again
        folder.mkdir()
        speakers = json.dumps([speaker for _, _, speaker in LINES])
        (folder / "speaker.json").write_text(speakers, encoding="utf-8")
    return _write_srt(out / "en.srt", [text for _, text, _ in LINES])


def _voice_panel(monkeypatch, source_sub, target_sub, cache_folder):
    """What the panel for the voices shows: (translation, speaker, source text)"""
    from videotrans.component import onlyone_set_role

    monkeypatch.setattr(onlyone_set_role, "QTimer", MagicMock())
    speakers = json.loads((cache_folder / "speaker.json").read_text(encoding="utf-8"))
    panel = MagicMock(
        target_sub=target_sub.as_posix(),
        source_srt_list_dict=get_subtitle_from_srt(source_sub.as_posix()),
        speaker_list_sub=speakers,
        speakers=dict.fromkeys(sorted(set(speakers))),
    )
    onlyone_set_role.SpeakerAssignmentDialog.load_table(panel)
    return [(it["text"], it["spk"], it["origin_text"]) for it in panel.display_data]


@pytest.mark.parametrize("deleted", [(), (3,), (1, 6)], ids=str)
def test_lines_keep_their_speaker(monkeypatch, tmp_path, recogn_panel, deleted):
    out, cache = tmp_path / "out", tmp_path / "tmp"
    source_sub = _recognized(out, cache)
    _delete_in_panel(monkeypatch, recogn_panel, deleted)

    _translate(source_sub, cache)

    kept = [it[1:] for i, it in enumerate(LINES, 1) if i not in deleted]
    texts = [it["text"] for it in get_subtitle_from_srt(source_sub)]
    for folder in (cache, out):
        speakers = json.loads((folder / "speaker.json").read_text(encoding="utf-8"))
        # the next panel gives the first line the first speaker, and so on
        assert list(zip_longest(texts, speakers)) == kept


@pytest.mark.parametrize("deleted", [(), (3,), (1, 6)], ids=str)
def test_lines_already_translated_keep_their_speaker(
    monkeypatch, tmp_path, recogn_panel, deleted
):
    out, cache = tmp_path / "out", tmp_path / "tmp"
    source_sub = _recognized(out, cache)
    # imported, or left by an earlier run: it isn't translated again, so it still
    # has the lines deleted from the recognized subtitles
    target_sub = _write_srt(out / "es.srt", TRANSLATION)
    _delete_in_panel(monkeypatch, recogn_panel, deleted)

    _translate(source_sub, cache)

    shown = _voice_panel(monkeypatch, source_sub, target_sub, cache)
    assert [text for text, _, _ in shown] == TRANSLATION
    for i, ((_, text, speaker), line) in enumerate(zip(LINES, shown), 1):
        if i in deleted:
            assert line[2] == ""
        else:
            assert line[1:] == (speaker, text)


def test_line_deleted_only_in_the_translation(monkeypatch, tmp_path, recogn_panel):
    out, cache = tmp_path / "out", tmp_path / "tmp"
    source_sub = _recognized(out, cache)
    target_sub = _write_srt(out / "es.srt", TRANSLATION)
    # the panel for the voices deletes the 3rd line, and the video is run again
    lines = target_sub.read_text(encoding="utf-8").split("\n\n")
    target_sub.write_text("\n\n".join(lines[:2] + lines[3:]), encoding="utf-8")

    shown = _voice_panel(monkeypatch, source_sub, target_sub, cache)

    kept = [it for i, it in enumerate(zip(TRANSLATION, LINES), 1) if i != 3]
    assert shown == [(text, spk, source) for text, (_, source, spk) in kept]
