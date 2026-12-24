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


@pytest.mark.parametrize("deleted", [(), (3,), (1, 6)], ids=str)
def test_lines_keep_their_speaker(monkeypatch, tmp_path, recogn_panel, deleted):
    out, cache = tmp_path / "out", tmp_path / "tmp"
    for folder in (out, cache):
        # subtitles imported with speaker tags have a speaker.json in the output
        # folder too, which is used when the video is translated again
        folder.mkdir()
        speakers = json.dumps([speaker for _, _, speaker in LINES])
        (folder / "speaker.json").write_text(speakers, encoding="utf-8")
    source_sub = out / "en.srt"
    source_sub.write_text(
        "\n".join(f"{i}\n{t}\n{text}\n" for i, (t, text, _) in enumerate(LINES, 1)),
        encoding="utf-8",
    )
    _delete_in_panel(monkeypatch, recogn_panel, deleted)

    _translate(source_sub, cache)

    kept = [it[1:] for i, it in enumerate(LINES, 1) if i not in deleted]
    texts = [it["text"] for it in get_subtitle_from_srt(source_sub)]
    for folder in (cache, out):
        speakers = json.loads((folder / "speaker.json").read_text(encoding="utf-8"))
        # the next panel gives the first line the first speaker, and so on
        assert list(zip_longest(texts, speakers)) == kept
