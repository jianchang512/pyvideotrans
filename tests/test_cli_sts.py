import sys

import pytest

import cli
from videotrans.configure import config
from videotrans.task import clean_life, translate_srt
from videotrans.util import gpus


@pytest.mark.parametrize("options, suffix, first, second", [
    ([], "", "Hello", ""),
    (["--trans_out_format", "1"], "-1", "Hello\n你好", "再见"),
    (["--trans_out_format", "2"], "-2", "你好\nHello", "再见"),
])
def test_sts_output(monkeypatch, tmp_path, options, suffix, first, second):
    source = tmp_path / "字幕.srt"
    cues = "1\n00:00:01,250 --> 00:00:02,750\n{}\n\n2\n00:00:03,000 --> 00:00:04,000\n{}\n\n"
    data = cues.format("你好", "再见").encode("utf-8")
    source.write_bytes(data)
    monkeypatch.setattr(config, "init_run", lambda: None)
    monkeypatch.setattr(config, "TEMP_DIR", str(tmp_path / "tmp"))
    monkeypatch.setattr(config.app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(config.app_cfg, "exit_soft", False)
    monkeypatch.setattr(config.app_cfg, "stoped_uuid_set", set())
    monkeypatch.setattr(gpus, "check_hardware_availability", lambda: None)
    monkeypatch.setattr(clean_life, "safe_quit", lambda: None)
    monkeypatch.setattr(cli, "setup_logging", lambda *args, **kwargs: None)

    def translate(text_list, **kwargs):
        # The provider omitted the second cue.
        text_list[0]["text"] = "Hello"
        return text_list[:1]

    monkeypatch.setattr(translate_srt, "run", translate)
    monkeypatch.setattr(sys, "argv", ["cli.py", "--task", "sts", "--name", str(source),
                                      "--target_language_code", "en", "--output-dir", str(tmp_path), *options])
    assert cli.main() == 0
    result = tmp_path / f"字幕.en{suffix}.srt"
    assert result.read_text(encoding="utf-8") == cues.format(first, second)
    assert source.read_bytes() == data
