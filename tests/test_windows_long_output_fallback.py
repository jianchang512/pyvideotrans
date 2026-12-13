import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from videotrans.configure.config import app_cfg
from videotrans.task import _stage_assemble
from videotrans.task._stage_assemble import AssembleMixin


class _Task(AssembleMixin):
    def __init__(self, cfg):
        self.cfg = cfg
        self.should_hebing = True
        self.should_dubbing = False
        self.is_audio_trans = False
        self.precent = 0
        self.video_codec_num = 264
        self.video_info = {"video_fps": 25, "streams_audio": 1}
        self.ended = []

    def _exit(self):
        return False

    def signal(self, **kwargs):
        pass

    def _get_origin_audio(self, output, duration_ms=0):
        Path(output).write_bytes(b"audio")

    def _hebing_pro(self, protxt):
        pass

    def set_end(self, success):
        self.ended.append(success)


def _make_task(target_dir, cache_dir, noextname):
    target_dir.mkdir(parents=True)
    cache_dir.mkdir(parents=True)
    novoice = cache_dir / "novoice.mp4"
    novoice.write_bytes(b"video")
    cfg = SimpleNamespace(
        app_mode="normal",
        cache_folder=cache_dir.as_posix(),
        name=(target_dir / "source.mp4").as_posix(),
        noextname=noextname,
        novoice_mp4=novoice.as_posix(),
        only_out_mp4=True,
        source_wav_output=(target_dir / "source.m4a").as_posix(),
        subtitle_type=0,
        target_dir=target_dir.as_posix(),
        target_wav=(cache_dir / "target.wav").as_posix(),
        target_wav_output=(target_dir / "target.m4a").as_posix(),
        targetdir_mp4=(target_dir / f"{noextname}.mp4").as_posix(),
        video_autorate=False,
    )
    task = _Task(cfg)
    task.uuid = "test"
    return task


def _install_assembly_stubs(monkeypatch, output_for_cache):
    monkeypatch.setattr(_stage_assemble, "get_video_duration", lambda path: 1000)
    monkeypatch.setattr(_stage_assemble, "get_audio_time", lambda path: 1000)
    monkeypatch.setattr(_stage_assemble, "is_novoice_mp4", lambda path, uuid: None)
    monkeypatch.setattr(_stage_assemble.platform, "system", lambda: "Windows")
    monkeypatch.setattr(app_cfg, "video_codec", "libx264")
    setting_values = {
        "out_video_ext": ".mp4",
        "crf": 23,
        "preset": "medium",
        "fps_mode": None,
    }
    monkeypatch.setattr(
        _stage_assemble.settings,
        "get",
        lambda key, default=None: setting_values.get(key, default),
    )

    def runffmpeg(cmd, cmd_dir=None, **kwargs):
        (Path(cmd_dir) / cmd[-1]).write_bytes(output_for_cache[Path(cmd_dir)])

    monkeypatch.setattr(_stage_assemble, "runffmpeg", runffmpeg)


def test_windows_long_output_fallback_updates_task_output(monkeypatch, tmp_path):
    target_dir = tmp_path / "output"
    cache_dir = tmp_path / "cache"
    task = _make_task(target_dir, cache_dir, "x" * 254)
    _install_assembly_stubs(monkeypatch, {cache_dir: b"result"})

    task._join_video_audio_srt()

    translated = Path(os.path.normpath(target_dir / "translated.mp4"))
    assert Path(task.cfg.targetdir_mp4) == translated
    assert translated.exists()

    task.task_done()

    assert task.ended == [True]
    assert translated.exists()
    assert not (tmp_path / "translated.mp4").exists()


def test_windows_long_full_path_fallback_updates_task_output(monkeypatch, tmp_path):
    deep_dir = tmp_path
    try:
        for index in range(4):
            deep_dir = deep_dir / (str(index) * 60)
        target_dir = deep_dir / "short-video-mp4"
        cache_dir = tmp_path / "cache"
        task = _make_task(target_dir, cache_dir, "short-video")
    except OSError as error:
        pytest.skip(f"OS cannot create the deep test path: {error}")

    assert len(task.cfg.noextname) <= 253
    assert len(task.cfg.targetdir_mp4) > 258
    _install_assembly_stubs(monkeypatch, {cache_dir: b"deep-result"})

    task._join_video_audio_srt()

    translated = Path(os.path.normpath(target_dir / "translated.mp4"))
    assert Path(task.cfg.targetdir_mp4) == translated
    assert translated.exists()

    task.task_done()

    assert task.ended == [True]
    assert translated.exists()


def test_two_windows_long_output_fallbacks_keep_separate_outputs(monkeypatch, tmp_path):
    output_dir = tmp_path / "output"
    first_target = output_dir / "first-video-mp4"
    second_target = output_dir / "second-video-mp4"
    first_cache = tmp_path / "first-cache"
    second_cache = tmp_path / "second-cache"
    first_task = _make_task(first_target, first_cache, "a" * 254)
    second_task = _make_task(second_target, second_cache, "b" * 254)
    _install_assembly_stubs(
        monkeypatch,
        {first_cache: b"first-result", second_cache: b"second-result"},
    )

    first_task._join_video_audio_srt()
    first_task.task_done()
    second_task._join_video_audio_srt()
    second_task.task_done()

    first_output = first_target / "translated.mp4"
    second_output = second_target / "translated.mp4"
    assert first_task.ended == [True]
    assert second_task.ended == [True]
    assert first_output.read_bytes() == b"first-result"
    assert second_output.read_bytes() == b"second-result"
    assert not (output_dir / "translated.mp4").exists()


def test_non_fallback_only_out_mp4_moves_to_parent(tmp_path):
    target_dir = tmp_path / "short-video-mp4"
    cache_dir = tmp_path / "cache"
    task = _make_task(target_dir, cache_dir, "short-video")
    produced = Path(task.cfg.targetdir_mp4)
    produced.write_bytes(b"result")

    task.task_done()

    moved = tmp_path / "short-video.mp4"
    assert task.ended == [True]
    assert moved.read_bytes() == b"result"
    assert not target_dir.exists()
