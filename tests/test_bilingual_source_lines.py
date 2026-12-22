import json
from pathlib import Path

import pytest

from videotrans import tts
from videotrans.configure.config import app_cfg
from videotrans.task import _stage_dubbing
from videotrans.task._base import BaseTask
from videotrans.task.taskcfg import SrtItem, TaskCfgVTT
from videotrans.task.trans_create import TransCreate
from videotrans.util.help_srt import get_subtitle_from_srt, ms_to_time_string

# (time, spoken text, translation) of each line of a dialogue
DIALOGUE = [
    ("00:00:01,000 --> 00:00:02,500", "你去哪儿了？", "Where were you?"),
    ("00:00:03,000 --> 00:00:03,600", "那个", "Um"),
    ("00:00:04,000 --> 00:00:05,500", "在车站", "At the station"),
    ("00:00:06,000 --> 00:00:07,000", "一整晚？", "All night?"),
    ("00:00:07,500 --> 00:00:08,500", "一整晚都在", "The whole night"),
]
TRANSLATED = [(time, translation) for time, _, translation in DIALOGUE]
# the translation and the spoken text of the lines that are left without line 2
PAIRS = [(it[2], it[1]) for it in DIALOGUE if it[2] != "Um"]


@pytest.fixture(autouse=True)
def _app(monkeypatch, tmp_path):
    # print progress messages instead of sending them to the GUI
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(app_cfg, "stoped_uuid_set", set())
    monkeypatch.setattr(app_cfg, "line_roles", {})
    # stands in for the TTS channel and for the cache shared between tasks
    monkeypatch.setattr(_stage_dubbing, "run_tts", lambda **kwargs: None)
    monkeypatch.setattr(_stage_dubbing, "DUBBING_CACHE", tmp_path.as_posix())


def _srt(lines):
    return "\n".join(
        f"{i}\n{time}\n{text}\n" for i, (time, text) in enumerate(lines, 1)
    )


def _task(tmp_path, target, voice_role="en-US-EmmaNeural"):
    """A recognized and translated video, to be saved with soft bilingual subtitles"""
    trk = TransCreate(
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
            subtitle_type=4,
        )
    )
    Path(trk.cfg.target_dir).mkdir()
    Path(trk.cfg.cache_folder).mkdir()
    source = _srt([(time, spoken) for time, spoken, _ in DIALOGUE])
    Path(trk.cfg.source_sub).write_text(source, encoding="utf-8")
    Path(trk.cfg.target_sub).write_text(_srt(target), encoding="utf-8")
    return trk


def _bilingual(trk):
    """The two languages of each subtitle that is embedded"""
    trk._process_subtitles()
    lines = get_subtitle_from_srt(f"{trk.cfg.target_dir}/shuang.srt")
    return [tuple(it["text"].split("\n")) for it in lines]


@pytest.mark.parametrize(
    "target",
    [
        # the panel saves the subtitles without the lines whose text was cleared
        [TRANSLATED[0], *TRANSLATED[2:]],
        # the panel can also change the time of a line
        [
            TRANSLATED[0],
            ("00:00:03,400 --> 00:00:05,300", "At the station"),
            *TRANSLATED[3:],
        ],
        # the model returned no translation for the line
        [TRANSLATED[0], (DIALOGUE[1][0], ""), *TRANSLATED[2:]],
    ],
    ids=["deleted", "deleted-and-retimed", "untranslated"],
)
def test_dubbed_lines_keep_their_source_text(tmp_path, target):
    trk = _task(tmp_path, target)

    trk.dubbing()

    # the spoken text is the transcript of the reference audio of a cloned voice
    assert [(it["text"], it["ref_text"]) for it in trk.queue_tts] == PAIRS

    # single-video mode passes the lines to the dubbing panel in a json file,
    # and align() moves them, e.g. when the video is slowed down, and saves them
    trk.queue_tts = json.loads(json.dumps(trk.queue_tts))
    for it in trk.queue_tts:
        it["startraw"] = ms_to_time_string(ms=it["start_time"] + 3000)
        it["endraw"] = ms_to_time_string(ms=it["end_time"] + 3000)
    trk._save_srt_target(trk.queue_tts, trk.cfg.target_sub)

    assert _bilingual(trk) == PAIRS


def test_all_lines_are_paired_when_nothing_is_deleted(tmp_path):
    trk = _task(tmp_path, TRANSLATED)

    trk.dubbing()

    pairs = [(translation, spoken) for _, spoken, translation in DIALOGUE]
    assert [(it["text"], it["ref_text"]) for it in trk.queue_tts] == pairs
    assert _bilingual(trk) == pairs


def test_subtitles_that_are_not_dubbed_are_paired_by_time(tmp_path):
    # an imported translation without lines 2 and 3 and with a line of its own
    ending = ("00:00:20,000 --> 00:00:22,000", "Subtitles by Ann")
    target = [TRANSLATED[0], *TRANSLATED[3:], ending]

    trk = _task(tmp_path, target, voice_role="No")

    assert _bilingual(trk) == [PAIRS[0], *PAIRS[2:], (ending[1],)]


def _lines(*times):
    return [SrtItem(start_time=start, end_time=end) for start, end in times]


def test_match_source_sub_with_lines_at_the_same_time():
    # a sign on screen during the dialogue, and two people who speak at once
    source = _lines((0, 9000), (1000, 2000), (3000, 4000), (3000, 4000), (5000, 6000))

    match = BaseTask.match_source_sub

    assert match(source, source[1:]) == [1, 2, 3, 4]
    assert match(source, [*source[:1], *source[2:]]) == [0, 2, 3, 4]
    # with as many lines on both sides, each line still belongs to its number
    assert match(source[:2], _lines((500, 700), (800, 900))) == [0, 1]
