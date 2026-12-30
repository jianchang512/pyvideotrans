import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from videotrans.configure.constants import DEFAULT_STYLE
from videotrans.util import _srt_ass

# a subtitle as _process_subtitles() writes it for "Hard Subtitles (Bilingual)"
# when the bottom language has a style of its own: the line of the bottom
# language starts with '###', and set_ass_font() gives it the Bottom style
SRT = "1\n00:00:01,000 --> 00:00:03,500\nHello there, friend.\n###你好，朋友。\n"

needs_ffmpeg = pytest.mark.skipif(
    shutil.which("ffmpeg") is None, reason="ffmpeg not found"
)


def convert(tmp_path, monkeypatch, style):
    """Saves the style to the legacy ass.json and converts the
    subtitle with set_ass_font(), which runs ffmpeg. Returns the .ass file"""
    (tmp_path / "videotrans").mkdir()
    (tmp_path / "videotrans" / "ass.json").write_text(
        json.dumps(style, indent=4), encoding="utf-8"
    )
    monkeypatch.setattr(_srt_ass, "ROOT_DIR", tmp_path.as_posix())
    srt = tmp_path / "shuang.srt"
    srt.write_text(SRT, encoding="utf-8")
    ass = _srt_ass.set_ass_font(srt.as_posix())
    return Path(ass).read_text(encoding="utf-8")


def styles(ass):
    """The fields of each style of the .ass file, by name: the font is the
    second field and the size the third"""
    found = {}
    for line in ass.splitlines():
        if line.startswith("Style:"):
            fields = line[len("Style:") :].strip().split(",")
            found[fields[0]] = fields
    return found


@needs_ffmpeg
def test_bottom_language_is_drawn_in_its_own_font(tmp_path, monkeypatch):
    style = dict(
        DEFAULT_STYLE, Fontname="Arial", Bottom_Fontname="SimHei", Bottom_Fontsize=20
    )

    ass = convert(tmp_path, monkeypatch, style)

    found = styles(ass)
    fonts = {name: fields[1] for name, fields in found.items()}
    assert fonts == {"Default": "Arial", "Bottom": "SimHei"}
    # the size of the bottom language is still its own
    assert found["Bottom"][2] == "20"
    # the second line is still drawn with the Bottom style
    dialogues = [line for line in ass.splitlines() if line.startswith("Dialogue:")]
    assert len(dialogues) == 1
    assert dialogues[0].endswith(r",Hello there, friend.\N{\rBottom}你好，朋友。{\r}")


@needs_ffmpeg
@pytest.mark.parametrize("bottom_font", [None, ""], ids=["missing", "empty"])
def test_bottom_language_without_a_font_uses_the_main_font(
    tmp_path, monkeypatch, bottom_font
):
    # an ass.json without the bottom font, or with an empty one. The main font
    # isn't Arial, the font set_ass_font() uses when ass.json has none
    style = dict(DEFAULT_STYLE, Fontname="SimHei", Bottom_Fontsize=20)
    if bottom_font is None:
        del style["Bottom_Fontname"]
    else:
        style["Bottom_Fontname"] = bottom_font

    ass = convert(tmp_path, monkeypatch, style)

    fonts = {name: fields[1] for name, fields in styles(ass).items()}
    assert fonts == {"Default": "SimHei", "Bottom": "SimHei"}


@needs_ffmpeg
@pytest.mark.parametrize(
    ("preset", "legacy", "bottom_font", "use_bottom"),
    [
        pytest.param('{"Fontname": "Arial", "Bottom_Fontname": "SimHei"}',
                     None, "SimHei", True, id="preset-only"),
        pytest.param('{"Fontname": "Arial", "Bottom_Fontname": "Arial"}',
                     "Verdana", "Arial", False, id="preset-overrides-legacy"),
        pytest.param(None, "Verdana", "Verdana", True, id="missing-preset"),
        pytest.param("{", "Verdana", None, False, id="broken-preset"),
    ],
)
def test_bilingual_hard_subtitles_use_selected_style(
    tmp_path, monkeypatch, preset, legacy, bottom_font, use_bottom
):
    from videotrans.task import _stage_subtitle

    presets = tmp_path / "models" / "asscfg"
    presets.mkdir(parents=True)
    (presets / "default.ini").write_text("News\n", encoding="utf-8")
    if preset is not None:
        (presets / "News.json").write_text(preset, encoding="utf-8")
    if legacy is not None:
        (tmp_path / "videotrans").mkdir()
        (tmp_path / "videotrans" / "ass.json").write_text(
            json.dumps({"Fontname": "Arial", "Bottom_Fontname": legacy}), encoding="utf-8"
        )
    monkeypatch.setattr(_srt_ass, "ROOT_DIR", tmp_path.as_posix())
    # The old marker check has its own copy of ROOT_DIR.
    monkeypatch.setattr(_stage_subtitle, "ROOT_DIR", tmp_path.as_posix(), raising=False)

    source = tmp_path / "source.srt"
    target = tmp_path / "target.srt"
    cue = "1\n00:00:01,000 --> 00:00:03,500\n"
    source.write_text(cue + "Bonjour\n", encoding="utf-8")
    target.write_text(cue + "Hello\n", encoding="utf-8")
    output = tmp_path / "output"
    output.mkdir()
    task = _stage_subtitle.SubtitleMixin()
    task.cfg = SimpleNamespace(
        subtitle_type=3, source_sub=source.as_posix(), target_sub=target.as_posix(),
        source_language_code="fr", target_language_code="en", output_srt=0,
        cache_folder=tmp_path.as_posix(), target_dir=output.as_posix(),
    )
    task.queue_tts = [{"source_index": 0}]

    name, _ = task._process_subtitles()

    ass = (tmp_path / name).read_text(encoding="utf-8")
    dialogue, = [line for line in ass.splitlines() if line.startswith("Dialogue:")]
    expected = r"Hello\N{\rBottom}Bonjour{\r}" if use_bottom else r"Hello\NBonjour"
    assert dialogue.split(",", 9)[-1] == expected
    found = styles(ass)
    if bottom_font is None:
        assert "Bottom" not in found
    else:
        assert found["Bottom"][1] == bottom_font
    assert (output / "shuang.srt").read_text(encoding="utf-8").endswith("Hello\nBonjour")
