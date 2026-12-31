import pytest

from videotrans.configure import config
from videotrans.configure.config import app_cfg, settings
from videotrans.task.speech2text import SpeechToText
from videotrans.task.taskcfg import TaskCfgSTT


@pytest.mark.parametrize("out_format", ["srt", "txt"])
@pytest.mark.parametrize("language, text, expected", [
    pytest.param(
        "zh-cn", "今天天气很好，我们打算先去公园散步，然后再去超市买一些水果和蔬菜。",
        ["今天天气很好 我们打算先去公园", "散步 然后再去超市买一些水果和蔬菜"], id="chinese"),
    pytest.param(
        "en", "Well, the weather is really nice today, so we are going to walk in the park first, "
              "and then we will buy some fruit.",
        ["Well the weather is really nice today", "so we are going to walk in the park",
         "first and then we will buy some fruit"], id="english"),
])
def test_remove_punct_keeps_the_line_wrapping(monkeypatch, tmp_path, language, text, expected, out_format):
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(app_cfg, "stoped_uuid_set", set())
    monkeypatch.setattr(config, "TEMP_DIR", (tmp_path / "tmp").as_posix())
    monkeypatch.setitem(settings, "cjk_len", 15)
    monkeypatch.setitem(settings, "other_len", 40)
    task = SpeechToText(cfg=TaskCfgSTT(uuid="talk", noextname="talk", target_dir=tmp_path.as_posix(),
                                       detect_language=language, fix_punc=2),
                        out_format=out_format)
    task.source_srt_list = [{"line": 1, "time": "00:00:00,000 --> 00:00:09,000", "text": text}]

    task.task_done()

    lines = (tmp_path / f"talk.{out_format}").read_text(encoding="utf-8").strip().splitlines()
    if out_format == "srt":
        lines = lines[2:]
    assert [line.strip() for line in lines] == expected
