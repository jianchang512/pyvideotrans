from pathlib import Path

import pytest

import cli
from videotrans.configure import config
from videotrans.configure.config import app_cfg
from videotrans.configure.constants import NOISE_MODELS
from videotrans.process.prepare_audio import remove_noise
from videotrans.task import _stage_recogn, speech2text
from videotrans.task.taskcfg import TaskCfgSTT, TaskCfgVTT
from videotrans.task.trans_create import TransCreate


class RecognitionStarted(Exception):
    pass


@pytest.mark.parametrize("task", ["stt", "vtv"])
def test_remove_noise_cleans_the_audio_before_the_recognition(monkeypatch, tmp_path, task):
    models = []

    def new_process(self, callback=None, title="", kwargs=None):
        assert callback is remove_noise
        models.append(kwargs["model_name"])
        return kwargs["output_file"]

    def recognize(**kwargs):
        raise RecognitionStarted(kwargs["audio_file"])

    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(app_cfg, "stoped_uuid_set", set())
    monkeypatch.setattr(config, "TEMP_DIR", (tmp_path / "tmp").as_posix())
    monkeypatch.setattr(speech2text.SpeechToText, "_new_process", new_process)
    monkeypatch.setattr(TransCreate, "_new_process", new_process)
    monkeypatch.setattr(speech2text, "run", recognize)
    monkeypatch.setattr(_stage_recogn, "run_recogn", recognize)

    talk = tmp_path / "talk.wav"
    talk.write_bytes(b"RIFF")
    args = cli.build_parser().parse_args([
        "--task", task, "--name", str(talk), "--remove_noise",
        "--source_language_code", "en", "--target_language_code", "zh-cn",
    ])
    common = cli.build_common_params(args, output_dir=str(tmp_path / "out"))
    if task == "stt":
        trk = speech2text.SpeechToText(cfg=TaskCfgSTT(**common, **cli.build_stt_params(args)), out_format="srt")
        audio = Path(trk.cfg.shibie_audio)
    else:
        trk = TransCreate(cfg=TaskCfgVTT(**common, **cli.build_vtv_params(args)))
        audio = Path(trk.cfg.source_wav)
    # the audio that prepare() extracts
    audio.parent.mkdir(parents=True, exist_ok=True)
    audio.write_bytes(b"RIFF")

    with pytest.raises(RecognitionStarted) as started:
        trk.recogn()

    # cli.py has no option for the model, so the task uses its default
    assert len(models) == 1 and models[0] in NOISE_MODELS
    assert Path(str(started.value)) != audio
