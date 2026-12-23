from pathlib import Path

import pytest

import cli
from videotrans.configure import config
from videotrans.configure.config import app_cfg
from videotrans.task.taskcfg import TaskCfgVTT
from videotrans.task.trans_create import TransCreate


@pytest.fixture
def videos(monkeypatch, tmp_path):
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(config, "TEMP_DIR", (tmp_path / "tmp").as_posix())
    folder = tmp_path / "videos"
    folder.mkdir()
    for name in ("talk.mp4", "trip.mp4"):
        (folder / name).write_bytes(b"video")
    return folder


def _translate(video, output_dir, *options):
    """Start --task vtv for the video, return its files with the subtitles and the translated video"""
    args = cli.build_parser().parse_args([
        "--task", "vtv", "--name", str(video),
        "--source_language_code", "zh-cn", "--target_language_code", "en",
        "--output-dir", str(output_dir), *options,
    ])
    params = {**cli.build_common_params(args, output_dir=args.output_dir), **cli.build_vtv_params(args)}
    cfg = TransCreate(cfg=TaskCfgVTT(**params)).cfg
    return Path(cfg.source_sub), Path(cfg.target_sub), Path(cfg.targetdir_mp4)


def _save(files):
    for file in files:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"result")


def test_vtv_keeps_the_files_in_the_output_dir(videos):
    (videos / "notes.txt").write_bytes(b"notes")

    # the videos are saved next to the originals
    _save(_translate(videos / "talk.mp4", videos))

    assert (videos / "notes.txt").read_bytes() == b"notes"
    assert (videos / "talk.mp4").read_bytes() == b"video"
    assert (videos / "trip.mp4").read_bytes() == b"video"


@pytest.mark.parametrize("options", [[], ["--no-clear-cache"]])
def test_vtv_keeps_the_results_of_each_video(videos, tmp_path, options):
    talk = _translate(videos / "talk.mp4", tmp_path / "translated", *options)
    _save(talk)

    trip = _translate(videos / "trip.mp4", tmp_path / "translated", *options)

    assert all(file.exists() for file in talk)
    # existing subtitles are reused instead of recognizing the speech of the video
    assert not any(file.exists() for file in trip)


@pytest.mark.parametrize("options, kept", [([], False), (["--no-clear-cache"], True)])
def test_vtv_clears_the_earlier_results_of_the_same_video(videos, tmp_path, options, kept):
    talk = _translate(videos / "talk.mp4", tmp_path / "translated")
    _save(talk)

    assert _translate(videos / "talk.mp4", tmp_path / "translated", *options) == talk

    assert [file.exists() for file in talk] == [kept] * 3


@pytest.mark.parametrize("task", ["stt", "tts", "sts"])
def test_other_tasks_save_in_the_output_dir_itself(videos, tmp_path, task):
    args = cli.build_parser().parse_args(["--task", task, "--name", str(videos / "talk.mp4")])
    params = cli.build_common_params(args, output_dir=str(tmp_path / "out"))
    assert Path(params["target_dir"]) == tmp_path / "out"
