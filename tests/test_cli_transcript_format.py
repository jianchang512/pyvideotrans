import os
import shutil
import sys
from pathlib import Path

import pytest

import cli
from videotrans.configure import config
from videotrans.configure.config import app_cfg, settings
from videotrans.task import clean_life, speech2text
from videotrans.util import gpus, help_ffmpeg


@pytest.fixture
def transcript(monkeypatch, tmp_path):
    output = tmp_path / "out"
    monkeypatch.setattr(config, "init_run", lambda: None)
    monkeypatch.setattr(config, "TEMP_DIR", (tmp_path / "tmp").as_posix())
    monkeypatch.setattr(config, "defaulelang", "en")
    monkeypatch.setattr(app_cfg, "stoped_uuid_set", set())
    monkeypatch.setattr(app_cfg, "exit_soft", False)
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(gpus, "check_hardware_availability", lambda: None)
    monkeypatch.setattr(clean_life, "safe_quit", lambda: None)
    monkeypatch.setattr(cli, "setup_logging", lambda *args, **kwargs: None)
    monkeypatch.setitem(settings, "ffmpeg_cmd", "")

    def prepare(task):
        Path(task.cfg.shibie_audio).touch()

    def recognize(**kwargs):
        return [{"line": 1, "time": "00:00:01,250 --> 00:00:03,500", "text": "你好， café"}]

    def diarize(task):
        Path(task.cfg.cache_folder, "speaker.json").write_text('["SPEAKER_00"]', encoding="utf-8")

    monkeypatch.setattr(speech2text.SpeechToText, "prepare", prepare)
    monkeypatch.setattr(speech2text, "run", recognize)
    monkeypatch.setattr(speech2text.SpeechToText, "diariz", diarize)

    def run(*options, video_name="sample talk.mp4"):
        video = tmp_path / video_name
        video.touch()
        monkeypatch.setattr(sys, "argv", ["cli.py", "--task", "stt", "--name", str(video),
                                          "--output-dir", str(output), "--enable_diariz", *options])
        return cli.main()

    return run, output


@pytest.mark.parametrize("options, extension, timestamp", [
    ([], "srt", "00:00:01,250 --> 00:00:03,500"),
    (["--output-format", "txt"], "txt", None),
    (["--output-format", "vtt"], "vtt", "00:01.250 --> 00:03.500"),
    (["--output-format", "ass"], "ass", "0:00:01.25,0:00:03.50"),
])
def test_cli_writes_requested_format(transcript, capsys, options, extension, timestamp):
    if extension in ("vtt", "ass") and shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not found")
    run, output = transcript
    assert run(*options) == 0
    result = output / f"sample talk.{extension}"
    content = result.read_text(encoding="utf-8")
    assert "[SPEAKER_00]你好， café" in content
    if timestamp:
        assert timestamp in content
    else:
        assert content == "[SPEAKER_00]你好， café"
    assert (output / "sample talk.srt").exists() == (extension in ("srt", "txt"))
    assert f"[Output File] {result.as_posix()}" in capsys.readouterr().out


@pytest.mark.parametrize("extension", ["vtt", "ass"])
def test_cli_conversion_preserves_existing_srt(transcript, extension):
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not found")
    run, output = transcript
    output.mkdir()
    existing = output / "sample talk.srt"
    edited = b"1\r\n00:00:01,250 --> 00:00:03,500\r\nHand-edited text\r\n"
    existing.write_bytes(edited)

    assert run("--output-format", extension) == 0
    assert existing.read_bytes() == edited
    assert "[SPEAKER_00]你好， café" in (output / f"sample talk.{extension}").read_text(encoding="utf-8")
    assert list(output.glob("*.srt")) == [existing]


def test_cli_conversion_preserves_existing_srt_with_long_stem(transcript, monkeypatch):
    run, output = transcript
    stem = "a" * 240
    output.mkdir()
    existing = output / f"{stem}.srt"
    existing.write_bytes(b"Hand-edited text")

    def convert(args):
        intermediate = Path(args[-2])
        assert intermediate.name.startswith("transcript-")
        assert "[SPEAKER_00]你好， café" in intermediate.read_text(encoding="utf-8")
        Path(args[-1]).write_text("WEBVTT\n", encoding="utf-8")

    monkeypatch.setattr(help_ffmpeg, "runffmpeg", convert)
    assert run("--output-format", "vtt", video_name=f"{stem}.mp4") == 0
    assert (output / f"{stem}.vtt").read_text(encoding="utf-8") == "WEBVTT\n"
    assert existing.read_bytes() == b"Hand-edited text"
    assert list(output.glob("*.srt")) == [existing]


def test_txt_puts_each_subtitle_on_its_own_line(transcript, monkeypatch):
    run, output = transcript
    cues = [{"line": i, "time": f"00:00:0{i},000 --> 00:00:0{i},900", "text": text}
            for i, text in enumerate(["one", "two", "three"], start=1)]
    monkeypatch.setattr(speech2text, "run", lambda **kwargs: cues)
    monkeypatch.setattr(speech2text.SpeechToText, "diariz", lambda task: None)
    assert run("--output-format", "txt") == 0
    content = (output / "sample talk.txt").read_bytes().decode("utf-8")
    assert content == os.linesep.join(["one", "two", "three"])


def test_cli_rejects_unsupported_format_before_recognition(transcript, monkeypatch):
    run, output = transcript
    monkeypatch.setattr(speech2text, "run", lambda **kwargs: pytest.fail("recognition started"))
    with pytest.raises(SystemExit) as exc:
        run("--output-format", "json")
    assert exc.value.code == 2
    assert not output.exists()


def test_cli_conversion_failure_keeps_srt(transcript, monkeypatch, capsys):
    run, output = transcript

    def fail(*args):
        raise RuntimeError("conversion failed")

    monkeypatch.setattr(help_ffmpeg, "runffmpeg", fail)
    assert run("--output-format", "vtt") == 1
    assert (output / "sample talk.srt").is_file()
    assert not (output / "sample talk.vtt").exists()
    captured = capsys.readouterr()
    assert "conversion failed" in captured.err
    assert "[Output File]" not in captured.out


def test_cli_conversion_failure_preserves_existing_srt(transcript, monkeypatch):
    run, output = transcript
    output.mkdir()
    existing = output / "sample talk.srt"
    edited = b"1\r\n00:00:01,250 --> 00:00:03,500\r\nHand-edited text\r\n"
    existing.write_bytes(edited)

    def fail(*args):
        raise RuntimeError("conversion failed")

    monkeypatch.setattr(help_ffmpeg, "runffmpeg", fail)
    assert run("--output-format", "vtt") == 1
    assert existing.read_bytes() == edited
    new_srts = [path for path in output.glob("*.srt") if path != existing]
    assert len(new_srts) == 1
    kept = new_srts[0]
    assert "[SPEAKER_00]你好， café" in kept.read_text(encoding="utf-8")
    kept_edited = b"1\r\n00:00:01,250 --> 00:00:03,500\r\nEdited after failure\r\n"
    kept.write_bytes(kept_edited)

    def convert(args):
        Path(args[-1]).write_text("WEBVTT\n", encoding="utf-8")

    monkeypatch.setattr(help_ffmpeg, "runffmpeg", convert)
    assert run("--output-format", "vtt") == 0
    assert (output / "sample talk.vtt").is_file()
    assert existing.read_bytes() == edited
    assert kept.read_bytes() == kept_edited
    assert set(output.glob("*.srt")) == {existing, kept}
