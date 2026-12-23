import pytest

import cli
from videotrans.configure import config
from videotrans.configure.config import app_cfg
from videotrans.task.speech2text import SpeechToText
from videotrans.task.taskcfg import TaskCfgSTT, TaskCfgVTT
from videotrans.task.trans_create import TransCreate


@pytest.mark.parametrize("options, speakers", [
    ([], 0),  # 0 means that the model decides
    (["--nums_diariz", "0"], 0),
    (["--nums_diariz", "2"], 2),
    (["--nums_diariz", "3"], 3),
])
@pytest.mark.parametrize("task", ["stt", "vtv"])
def test_the_model_is_asked_for_the_given_number_of_speakers(monkeypatch, tmp_path, task, options, speakers):
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(config, "TEMP_DIR", (tmp_path / "tmp").as_posix())
    (tmp_path / "talk.mp4").write_bytes(b"video")
    args = cli.build_parser().parse_args([
        "--task", task, "--name", str(tmp_path / "talk.mp4"), "--output-dir", str(tmp_path / "out"),
        "--source_language_code", "en", "--target_language_code", "zh-cn", "--enable_diariz", *options,
    ])
    params = cli.build_common_params(args, output_dir=args.output_dir)

    if task == "stt":
        trk = SpeechToText(cfg=TaskCfgSTT(**params, **cli.build_stt_params(args)), out_format="srt")
    else:
        trk = TransCreate(cfg=TaskCfgVTT(**params, **cli.build_vtv_params(args)))

    assert trk.max_speakers == speakers
