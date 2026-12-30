import pytest

from videotrans.task._stage_subtitle import SubtitleMixin
from videotrans.task.taskcfg import TaskCfgVTT
from videotrans.translator import LANGNAME_DICT


@pytest.mark.parametrize(
    ("target_code", "display_code"),
    [("fr", "en"), ("", "fr")],
    ids=["target-code-takes-precedence", "display-name-fallback"],
)
def test_soft_subtitle_uses_target_language(tmp_path, target_code, display_code):
    target_sub = tmp_path / "target.srt"
    target_sub.write_text("1\n00:00:00,250 --> 00:00:01,250\nBonjour\n", encoding="utf-8")
    task = SubtitleMixin()
    task.cfg = TaskCfgVTT(
        cache_folder=str(tmp_path),
        source_sub=str(tmp_path / "en.srt"),
        target_sub=str(target_sub),
        source_language_code="en",
        target_language_code=target_code,
        target_language=LANGNAME_DICT[display_code],
        subtitle_type=2,
    )

    _, subtitle_code = task._process_subtitles()

    assert subtitle_code == "fra"
