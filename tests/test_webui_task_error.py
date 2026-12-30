from pathlib import Path
from unittest.mock import MagicMock

import pytest


def test_failed_tasks_restore_start_and_allow_retry(tmp_path, monkeypatch):
    pytest.importorskip("gradio")
    import webui
    from videotrans.task import trans_create

    monkeypatch.setattr(webui, "ROOT_DIR", str(tmp_path))
    monkeypatch.setattr(webui, "TEMP_DIR", str(tmp_path / "cache"))
    monkeypatch.setattr(webui.app_cfg, "current_status", "stop")
    monkeypatch.setattr(webui.app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(webui.app_cfg, "exit_soft", False)
    app = webui.build_ui()
    callback = next(fn for fn in app.fns.values() if fn.fn.__name__ == "run_translation")
    args = [component.value for component in callback.inputs]

    def run(path):
        args[0] = str(path)
        results = list(callback.fn(*args))
        assert results[0][1:3] == (None, [])
        assert results[0][3]["interactive"] is False
        assert results[-1][3]["interactive"] is True
        assert results[-1][3]["value"] == webui.tr("Start")
        return results[-1]

    missing = tmp_path / "missing.mp4"
    log, preview, files, _ = run(missing)
    assert "FileNotFoundError" in log and str(missing) in log
    assert (preview, files) == (None, [])

    media = tmp_path / "video.mp4"
    media.touch()
    task = MagicMock()
    task.trans.side_effect = RuntimeError("translation stage failed")
    monkeypatch.setattr(trans_create, "TransCreate", lambda cfg: task)
    log, preview, files, _ = run(media)
    assert "RuntimeError: translation stage failed" in log
    assert (preview, files) == (None, [])
    task.dubbing.assert_not_called()

    def assemble():
        output = tmp_path / "output" / "video-mp4"
        (output / "result.mp4").touch()
        (output / "result.srt").touch()

    task.trans.side_effect = None
    task.assembling.side_effect = assemble
    log, preview, files, _ = run(media)
    assert webui.tr("All tasks completed!") in log
    assert Path(preview).name == "result.mp4"
    assert [Path(file).name for file in files] == ["result.srt"]
    task.task_done.assert_called_once()
