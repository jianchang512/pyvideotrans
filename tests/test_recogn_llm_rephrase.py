from pathlib import Path

import pytest

from videotrans.configure.config import app_cfg
from videotrans.task import _base, _stage_recogn
from videotrans.task.taskcfg import SrtItem, TaskCfgVTT
from videotrans.task.trans_create import TransCreate
from videotrans.util.help_srt import get_subtitle_from_srt, ms_to_time_string


def _lines(*lines):
    subtitles = []
    for i, (start, end, text) in enumerate(lines, 1):
        startraw, endraw = ms_to_time_string(ms=start), ms_to_time_string(ms=end)
        subtitles.append(
            SrtItem(
                line=i,
                start_time=start,
                end_time=end,
                startraw=startraw,
                endraw=endraw,
                time=f"{startraw} --> {endraw}",
                text=text,
            )
        )
    return subtitles


RECOGNIZED = [(500, 2000, "helo wrld this"), (2000, 4000, "is a test")]
REPHRASED = [(500, 1500, "Hello world."), (1500, 4000, "This is a test.")]


@pytest.mark.parametrize(
    "answer, expected",
    [
        pytest.param(REPHRASED, REPHRASED, id="rephrased"),
        # without a usable answer, the recognized lines are kept
        pytest.param([], RECOGNIZED, id="no-answer"),
    ],
)
def test_llm_rephrase_is_in_the_subtitles_that_are_translated(
    tmp_path, monkeypatch, answer, expected
):
    class Model:
        def llm_segment(self, subtitles, step=""):
            return _lines(*answer)

    # print progress messages instead of sending them to the GUI
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(app_cfg, "stoped_uuid_set", set())
    monkeypatch.setattr(_stage_recogn, "run_recogn", lambda **kwargs: _lines(*RECOGNIZED))
    monkeypatch.setattr(_base, "get_model_transobj", lambda **kwargs: Model())
    trk = TransCreate(
        cfg=TaskCfgVTT(
            name=(tmp_path / "video.mp4").as_posix(),
            noextname="video",
            uuid="video-uuid",
            target_dir=(tmp_path / "out").as_posix(),
            cache_folder=(tmp_path / "tmp").as_posix(),
            source_language_code="en",
            target_language_code="zh-cn",
            rephrase=True,
        )
    )
    Path(trk.cfg.target_dir).mkdir(parents=True)
    Path(trk.cfg.cache_folder).mkdir(parents=True)
    # the audio that prepare() extracts from the video
    Path(trk.cfg.source_wav).write_bytes(b"RIFF")

    trk.recogn()

    # translation and dubbing read the subtitle file
    saved = get_subtitle_from_srt(trk.cfg.source_sub)
    assert [(it["start_time"], it["end_time"], it["text"]) for it in saved] == expected
