from pathlib import Path

import pytest

from videotrans import tts
from videotrans.configure.config import app_cfg
from videotrans.task import (
    _rate,
    _stage_align,
    _stage_dubbing,
    _stage_translate,
    translate_srt,
)
from videotrans.task.taskcfg import TaskCfgSTS, TaskCfgVTT
from videotrans.task.trans_create import TransCreate
from videotrans.util.help_srt import get_subtitle_from_srt

# Each line and what is saved of it. The prompts for AI translation ask for an
# ellipsis where a sentence goes on in the next subtitle, only that is removed.
LINES = [
    ("Good morning.", "Good morning."),
    ("I opened the door...", "I opened the door"),
    ("...and nobody was there.", "and nobody was there."),
    (".NET runs on Linux, too.", ".NET runs on Linux, too."),
    ("我打开门……", "我打开门"),
    ("……外面没有人。", "外面没有人。"),
]
SAVED = [saved for _, saved in LINES]


class _NoSpeedChange:
    # stands in for the alignment of the dubbing
    def __init__(self, queue_tts, **kwargs):
        self.queue_tts = queue_tts

    def run(self):
        return self.queue_tts


@pytest.fixture(autouse=True)
def _app(monkeypatch, tmp_path):
    # print progress messages instead of sending them to the GUI
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(app_cfg, "stoped_uuid_set", set())
    monkeypatch.setattr(app_cfg, "line_roles", {})
    # stand in for the translation channel, which returns the lines as they are
    for stage, name in ((translate_srt, "run"), (_stage_translate, "run_trans")):
        monkeypatch.setattr(stage, name, lambda *, text_list, **kwargs: text_list)
    # stands in for the TTS channel and for the cache shared between tasks
    monkeypatch.setattr(_stage_dubbing, "run_tts", lambda **kwargs: None)
    monkeypatch.setattr(_stage_dubbing, "DUBBING_CACHE", tmp_path.as_posix())
    monkeypatch.setattr(_stage_align, "down_zip", lambda *args: None)
    monkeypatch.setattr(_rate, "SpeedRate", _NoSpeedChange)


def _write(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(
            f"{i}\n00:00:0{i},000 --> 00:00:0{i},900\n{text}\n"
            for i, (text, _) in enumerate(LINES, 1)
        ),
        encoding="utf-8",
    )


def _texts(path):
    return [it["text"] for it in get_subtitle_from_srt(path)]


def _video(tmp_path, voice_role):
    return TransCreate(
        cfg=TaskCfgVTT(
            name=(tmp_path / "talk.mp4").as_posix(),
            noextname="talk",
            uuid="talk-uuid",
            target_dir=(tmp_path / "out").as_posix(),
            cache_folder=(tmp_path / "tmp").as_posix(),
            source_language_code="zh-cn",
            target_language_code="en",
            voice_role=voice_role,
            tts_type=tts.EDGE_TTS,
        )
    )


def test_translated_subtitle_file(tmp_path):
    source = tmp_path / "talk.srt"
    _write(source)
    trk = translate_srt.TranslateSrt(
        cfg=TaskCfgSTS(
            name=source.as_posix(),
            noextname="talk",
            uuid="talk-uuid",
            target_dir=(tmp_path / "out").as_posix(),
            target_language_code="en",
        )
    )
    trk.trans()
    assert _texts(trk.cfg.target_sub) == SAVED


def test_translated_video_without_dubbing(tmp_path):
    trk = _video(tmp_path, voice_role="No")
    _write(trk.cfg.source_sub)
    trk.trans()
    assert _texts(trk.cfg.target_sub) == SAVED


def test_translated_video_with_dubbing(tmp_path):
    trk = _video(tmp_path, voice_role="en-US-EmmaNeural")
    _write(trk.cfg.source_sub)
    trk.trans()
    trk.dubbing()
    trk.align()
    assert _texts(trk.cfg.source_sub) == SAVED
    assert _texts(trk.cfg.target_sub) == SAVED
