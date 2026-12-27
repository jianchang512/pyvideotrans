import codecs
import os
import shutil
from unittest.mock import MagicMock

import pytest
from PySide6 import QtCore

from videotrans import winform
from videotrans.configure import config
from videotrans.configure._app_params import AppParams
from videotrans.configure.config import tr
from videotrans.util import help_misc
from videotrans.winform import fn_subtitlescover

SRT = (
    "1\r\n00:00:01,000 --> 00:00:03,500\r\nHello there, friend.\r\n\r\n"
    "2\r\n00:00:04,000 --> 00:00:06,200\r\n你好，世界\r\n"
)
ASS = (
    "[Script Info]\r\nScriptType: v4.00+\r\n\r\n"
    "[V4+ Styles]\r\n"
    "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\r\n"
    "Style: Default,Arial,48,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,2,0,2,10,10,10,1\r\n\r\n"
    "[Events]\r\n"
    "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\r\n"
    "Dialogue: 0,0:00:01.00,0:00:03.50,Default,,0,0,0,,Hello there, friend.\r\n"
    "Dialogue: 0,0:00:04.00,0:00:06.20,Default,,0,0,0,,你好，世界\r\n"
)
VTT = (
    "WEBVTT\r\n\r\n"
    "STYLE\r\n::cue { color: lime; }\r\n\r\n"
    "NOTE This note must be preserved\r\n\r\n"
    "00:00:01.000 --> 00:00:03.500 line:10% align:start\r\n"
    "Hello there, friend.\r\n\r\n"
    "00:00:04.000 --> 00:00:06.200\r\n你好，世界\r\n"
)
# the texts of the two subtitles in each file
LINES = ["Hello there, friend.", "你好，世界"]

# the file chosen in the window and the target format. ffmpeg converts the
# file, and for TXT converts .ass and .vtt to SRT first; TXT from an .srt file
# is read without ffmpeg, with get_subtitle_from_srt(), and a file of the
# target format is copied
CONVERSIONS = [
    pytest.param("talk.srt", SRT, "ass", id="srt-to-ass"),
    pytest.param("talk.srt", SRT, "vtt", id="srt-to-vtt"),
    pytest.param("talk.srt", SRT, "txt", id="srt-to-txt"),
    pytest.param("talk.ass", ASS, "srt", id="ass-to-srt"),
    pytest.param("talk.ass", ASS, "vtt", id="ass-to-vtt"),
    pytest.param("talk.ass", ASS, "txt", id="ass-to-txt"),
    pytest.param("talk.vtt", VTT, "srt", id="vtt-to-srt"),
    pytest.param("talk.vtt", VTT, "ass", id="vtt-to-ass"),
    pytest.param("talk.vtt", VTT, "txt", id="vtt-to-txt"),
]
# The endian-specific codecs do not write a BOM.
BOMS = {
    "utf-16-le": codecs.BOM_UTF16_LE,
    "utf-16-be": codecs.BOM_UTF16_BE,
    "utf-32-le": codecs.BOM_UTF32_LE,
    "utf-32-be": codecs.BOM_UTF32_BE,
}
ENCODINGS = ["utf-8", "utf-8-sig", "gbk", *BOMS]

needs_ffmpeg = pytest.mark.skipif(
    shutil.which("ffmpeg") is None, reason="ffmpeg not found"
)


class Thread:
    """Stands in for QThread: start() runs the conversion at once"""

    def __init__(self, parent=None):
        pass

    def start(self):
        self.run()


class Signal:
    """Stands in for Signal: emit() passes the message to the window's feed()"""

    def __init__(self, *types):
        self.slots = []

    def connect(self, slot):
        self.slots.append(slot)

    def emit(self, text):
        for slot in self.slots:
            slot(text)


@pytest.fixture
def window(monkeypatch, tmp_path):
    """Stands in for the window, whose widgets hold what the user chose"""
    win = MagicMock()
    monkeypatch.setattr(winform, "get_cls", lambda name: lambda: win)
    # openwin() imports them from PySide6.QtCore when it is called
    monkeypatch.setattr(QtCore, "QThread", Thread)
    monkeypatch.setattr(QtCore, "Signal", Signal)
    # the output folder shown at the bottom of the window: the window creates it
    out = tmp_path / "out"
    out.mkdir()
    win.output_data.text.return_value = out.as_posix()
    temp = tmp_path / "tmp"
    temp.mkdir()
    monkeypatch.setattr(config, "TEMP_DIR", temp.as_posix())
    # params of its own: openwin() reads the last target format from them, and
    # Start keeps the chosen one there without saving it to params.json
    params = AppParams(_json_path=(tmp_path / "params.json").as_posix())
    monkeypatch.setattr(params, "save", lambda: None)
    monkeypatch.setattr(config, "params", params)
    # instead of a dialog, an error shown by the window fails the test
    monkeypatch.setattr(help_misc, "show_error", pytest.fail)
    fn_subtitlescover.openwin()
    return win


@needs_ffmpeg
@pytest.mark.parametrize("encoding", ENCODINGS)
@pytest.mark.parametrize("name, text, target", CONVERSIONS)
def test_converted_file_has_every_subtitle(
    window, tmp_path, name, text, target, encoding
):
    file = tmp_path / "subs" / name
    file.parent.mkdir()
    data = BOMS.get(encoding, b"") + text.encode(encoding)
    file.write_bytes(data)
    # the chosen file and target format
    window.subtitlefiles = [file.as_posix()]
    window.formatlist.currentText.return_value = target

    start = window.startbtn.clicked.connect.call_args.args[0]
    start()

    # the result has the name of the chosen file, and is saved as UTF-8
    result = tmp_path / "out" / f"talk.{target}"
    converted = result.read_text(encoding="utf-8")
    assert [line in converted for line in LINES] == [True, True]
    # the window reports that every file has been converted
    window.logs.setText.assert_called_with(tr("quanbuend"))
    # the chosen file is left as it is
    assert file.read_bytes() == data
    assert not any((tmp_path / "tmp").iterdir())


def test_srt_to_txt_reports_progress_for_every_file(window, tmp_path):
    subs = tmp_path / "subs"
    subs.mkdir()
    files = [subs / "one.srt", subs / "two.srt"]
    for file in files:
        file.write_bytes(SRT.encode("utf-8"))
    window.subtitlefiles = [file.as_posix() for file in files]
    window.formatlist.currentText.return_value = "txt"

    start = window.startbtn.clicked.connect.call_args.args[0]
    start()

    for file in files:
        result = tmp_path / "out" / f"{file.stem}.txt"
        assert result.is_file()
        converted = result.read_text(encoding="utf-8")
        assert [line in converted for line in LINES] == [True, True]
    texts = [call.args[0] for call in window.logs.setText.call_args_list]
    assert texts[-3:] == ["50.0%", "100.0%", tr("quanbuend")]


@needs_ffmpeg
def test_ass_to_txt_reports_progress(window, tmp_path):
    file = tmp_path / "subs" / "talk.ass"
    file.parent.mkdir()
    file.write_bytes(ASS.encode("utf-8"))
    window.subtitlefiles = [file.as_posix()]
    window.formatlist.currentText.return_value = "txt"

    start = window.startbtn.clicked.connect.call_args.args[0]
    start()

    result = tmp_path / "out" / "talk.txt"
    assert result.is_file()
    converted = result.read_text(encoding="utf-8")
    assert [line in converted for line in LINES] == [True, True]
    texts = [call.args[0] for call in window.logs.setText.call_args_list]
    assert texts[-2:] == ["100.0%", tr("quanbuend")]


# TXT from an .srt file is read without ffmpeg, VTT is converted by ffmpeg
@pytest.mark.parametrize(
    "target, data",
    [
        pytest.param("txt", b"", id="txt"),
        pytest.param("vtt", b"", marks=needs_ffmpeg, id="vtt"),
        pytest.param("vtt", codecs.BOM_UTF32_LE, marks=needs_ffmpeg, id="vtt-bom-only"),
    ],
)
def test_empty_file_does_not_stop_the_batch(window, monkeypatch, tmp_path, target, data):
    # the error is shown instead of failing the test: open the window again
    errors = []
    monkeypatch.setattr(help_misc, "show_error", errors.append)
    fn_subtitlescover.openwin()
    subs = tmp_path / "subs"
    subs.mkdir()
    files = [subs / name for name in ("one.srt", "empty.srt", "three.srt")]
    files[0].write_bytes(SRT.encode("utf-8"))
    # A BOM alone decodes to an empty file. The VTT path must clean up the
    # temporary UTF-8 copy even when ffmpeg fails to read it.
    files[1].write_bytes(data)
    files[2].write_bytes(SRT.encode("utf-8"))
    window.subtitlefiles = [file.as_posix() for file in files]
    window.formatlist.currentText.return_value = target

    start = window.startbtn.clicked.connect.call_args_list[-1].args[0]
    start()

    # the files after the empty one are still converted
    results = tmp_path / "out"
    for name in ("one", "three"):
        converted = (results / f"{name}.{target}").read_text(encoding="utf-8")
        assert [line in converted for line in LINES] == [True, True]
    # the window shows one error, naming only the empty file, after the
    # progress of every file
    assert len(errors) == 1
    assert "empty.srt" in errors[0]
    assert "one.srt" not in errors[0] and "three.srt" not in errors[0]
    assert files[1].read_bytes() == data
    assert not any((tmp_path / "tmp").iterdir())
    texts = [call.args[0] for call in window.logs.setText.call_args_list]
    assert texts[-4:] == ["33.33%", "66.67%", "100.0%", errors[0]]


@needs_ffmpeg
def test_file_neither_utf8_nor_gbk_does_not_stop_the_batch(window, tmp_path):
    # a Big5 file can't be read as GBK either: it goes to ffmpeg as it is, as
    # before, and the files after it are still converted
    with pytest.raises(UnicodeDecodeError):
        SRT.encode("big5").decode("gbk")
    subs = tmp_path / "subs"
    subs.mkdir()
    (subs / "one.srt").write_bytes(SRT.encode("utf-8"))
    (subs / "two.srt").write_bytes(SRT.encode("big5"))
    (subs / "three.ass").write_bytes(ASS.encode("utf-8"))
    window.subtitlefiles = [
        (subs / name).as_posix() for name in ("one.srt", "two.srt", "three.ass")
    ]
    window.formatlist.currentText.return_value = "vtt"

    start = window.startbtn.clicked.connect.call_args.args[0]
    start()

    results = tmp_path / "out"
    for name in ("one", "three"):
        converted = (results / f"{name}.vtt").read_text(encoding="utf-8")
        assert [line in converted for line in LINES] == [True, True]
    # ffmpeg keeps the plain-ASCII subtitle of the Big5 file, as before
    assert LINES[0] in (results / "two.vtt").read_text(encoding="utf-8")
    window.logs.setText.assert_called_with(tr("quanbuend"))


@pytest.mark.parametrize(
    "name, data, target",
    [
        pytest.param("Talk.SRT", SRT.encode("gbk"), "srt", id="srt-gbk"),
        pytest.param("talk.ass", ASS.encode("utf-8"), "ass", id="ass"),
        pytest.param("talk.vtt", VTT.encode("utf-8"), "vtt", id="vtt"),
    ],
)
def test_file_in_target_format_is_copied_byte_for_byte(
    window, tmp_path, name, data, target
):
    file = tmp_path / "subs" / name
    file.parent.mkdir()
    file.write_bytes(data)
    window.subtitlefiles = [file.as_posix()]
    window.formatlist.currentText.return_value = target

    start = window.startbtn.clicked.connect.call_args.args[0]
    start()

    assert (tmp_path / "out" / name).read_bytes() == data
    assert file.read_bytes() == data
    window.logs.setText.assert_any_call("100.0%")
    window.logs.setText.assert_called_with(tr("quanbuend"))


@needs_ffmpeg
def test_target_format_file_in_output_folder_does_not_stop_batch(window, tmp_path):
    subs = tmp_path / "subs"
    subs.mkdir()
    unchanged = subs / "one.vtt"
    unchanged_data = VTT.encode("utf-8")
    unchanged.write_bytes(unchanged_data)
    converted_input = subs / "two.srt"
    converted_input.write_bytes(SRT.encode("utf-8"))
    window.output_data.text.return_value = subs.as_posix()
    window.subtitlefiles = [unchanged.as_posix(), converted_input.as_posix()]
    window.formatlist.currentText.return_value = "vtt"

    start = window.startbtn.clicked.connect.call_args.args[0]
    start()

    assert unchanged.read_bytes() == unchanged_data
    converted = (subs / "two.vtt").read_text(encoding="utf-8")
    assert [line in converted for line in LINES] == [True, True]
    window.logs.setText.assert_called_with(tr("quanbuend"))


def test_hard_link_in_output_folder_does_not_stop_batch(window, tmp_path):
    file = tmp_path / "subs" / "talk.vtt"
    file.parent.mkdir()
    data = VTT.encode("utf-8")
    file.write_bytes(data)
    target = tmp_path / "out" / file.name
    os.link(file, target)
    window.subtitlefiles = [file.as_posix()]
    window.formatlist.currentText.return_value = "vtt"

    start = window.startbtn.clicked.connect.call_args.args[0]
    start()

    assert file.read_bytes() == data
    assert target.read_bytes() == data
    window.logs.setText.assert_called_with(tr("quanbuend"))
