from pathlib import Path

import pytest


@pytest.mark.parametrize(
    "target, voice, subtitle_type, error",
    [
        ("-", "No", 0, None),
        ("-", "No", 1, "Target language must be selected to embed subtitles"),
        ("-", "en-US-AriaNeural", 0, "Target language is required for dubbing"),
        ("fr", "No", 0, None),
        ("en", "en-US-AriaNeural", 0, None),
    ],
)
def test_start_target_language(tmp_path, monkeypatch, target, voice, subtitle_type, error):
    pytest.importorskip("gradio")
    import webui
    from videotrans.task import _stage_recogn, _stage_translate, trans_create

    monkeypatch.setattr(webui, "ROOT_DIR", str(tmp_path))
    monkeypatch.setattr(webui, "TEMP_DIR", str(tmp_path / "cache"))
    monkeypatch.setattr(webui.app_cfg, "current_status", "stop")
    monkeypatch.setattr(webui.app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(webui.app_cfg, "exit_soft", False)
    app = webui.build_ui()
    start = next(fn for fn in app.fns.values() if fn.fn.__name__ == "run_translation")
    args = [component.value for component in start.inputs]
    media = tmp_path / "sample.mp4"
    media.touch()
    args[0], args[4], args[5], args[7] = str(media), "en", target, voice
    args[14] = next(label for label, value in webui.SUBTITLE_TYPES.items() if value == subtitle_type)
    args[8:11] = [False, False, False]
    args[15:18] = [False, webui.tr("Default punctuation"), False]
    if target == "-" and error is None:
        # Gemini's voice list has no "No" entry of its own.
        args[6] = webui.TTS_NAMES[webui.tts.GEMINI_TTS]
        update_roles = next(fn for fn in app.fns.values() if fn.fn.__name__ == "update_voice_roles")
        role_update = update_roles.fn(args[6], target)
        assert role_update["choices"] == ["No"]
        args[7] = role_update["value"]

    tasks = []
    translations = []

    def prepare(task):
        tasks.append(task)
        assert task.cfg.target_language_code == (None if target == "-" else target)
        assert Path(task.cfg.target_sub).name != "-.srt"
        assert task.should_trans == (target == "fr")
        assert task.should_dubbing == (target == "en")
        Path(task.cfg.target_dir).mkdir(parents=True)
        Path(task.cfg.source_wav).parent.mkdir(parents=True)
        Path(task.cfg.source_wav).write_bytes(b"audio")

    def translate(target_code, text_list, **kwargs):
        translations.append(target_code)
        for item in text_list:
            item["text"] = "Bonjour"
        return text_list

    task_class = trans_create.TransCreate
    monkeypatch.setattr(task_class, "prepare", prepare)
    monkeypatch.setattr(task_class, "dubbing", lambda task: None)
    monkeypatch.setattr(task_class, "align", lambda task: None)
    monkeypatch.setattr(task_class, "assembling", lambda task: None)
    monkeypatch.setattr(
        _stage_recogn, "run_recogn",
        lambda **kwargs: [{"line": 1, "time": "00:00:00,000 --> 00:00:01,000", "text": "Hello"}],
    )
    monkeypatch.setattr(_stage_translate, "run_trans", translate)

    log, _, files, button = list(start.fn(*args))[-1]
    assert button["interactive"]
    if error:
        assert webui.tr(error) in log
        assert not tasks
        assert not (tmp_path / "output").exists()
        return

    assert webui.tr("All tasks completed!") in log, log
    assert translations == (["fr"] if target == "fr" else [])
    assert [Path(file).name for file in files] == (["en.srt", "fr.srt"] if target == "fr" else ["en.srt"])
    assert "Hello" in Path(files[0]).read_text(encoding="utf-8")
