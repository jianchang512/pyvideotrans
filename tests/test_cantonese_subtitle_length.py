from pathlib import Path

import pytest

from videotrans.configure.config import app_cfg, settings
from videotrans.task.taskcfg import TaskCfgVTT
from videotrans.task.trans_create import TransCreate
from videotrans.util.help_srt import get_subtitle_from_srt

CANTONESE = "今日天氣好好，我哋不如一齊去海邊行吓啦，順便食啲嘢先返屋企"


@pytest.fixture(autouse=True)
def _app(monkeypatch):
    # print progress messages instead of sending them to the GUI
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(app_cfg, "stoped_uuid_set", set())
    monkeypatch.setattr(settings, "cjk_len", 15)
    monkeypatch.setattr(settings, "other_len", 40)


# 2: soft subtitles, 4: soft bilingual subtitles
@pytest.mark.parametrize("subtitle_type", [2, 4])
def test_cantonese_translation_uses_the_cjk_line_length(tmp_path, subtitle_type):
    trk = TransCreate(
        cfg=TaskCfgVTT(
            name=(tmp_path / "talk.mp4").as_posix(),
            noextname="talk",
            uuid="talk-uuid",
            target_dir=(tmp_path / "out").as_posix(),
            cache_folder=(tmp_path / "tmp").as_posix(),
            source_language_code="en",
            target_language="Cantonese",
            target_language_code="yue",
            subtitle_type=subtitle_type,
        )
    )
    Path(trk.cfg.target_dir).mkdir()
    Path(trk.cfg.cache_folder).mkdir()
    for path, text in ((trk.cfg.source_sub, "Nice weather"), (trk.cfg.target_sub, CANTONESE)):
        Path(path).write_text(
            f"1\n00:00:01,000 --> 00:00:07,000\n{text}\n", encoding="utf-8"
        )

    name, _ = trk._process_subtitles()

    text = get_subtitle_from_srt(f"{trk.cfg.cache_folder}/{name}")[0]["text"]
    lines = [line for line in text.split("\n") if line != "Nice weather"]
    assert "".join(lines) == CANTONESE
    assert [len(line) for line in lines] == [15, 14]
