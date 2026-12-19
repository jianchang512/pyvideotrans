from videotrans import tts
from videotrans.configure.config import app_cfg
from videotrans.task.dubbing import DubbingSrt
from videotrans.task.taskcfg import TaskCfgTTS


def test_uppercase_txt_is_dubbed_as_plain_text(monkeypatch, tmp_path):
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    imported = tmp_path / "notes.TXT"
    imported.write_text("First line\nSecond line\n", encoding="utf-8")
    cfg = TaskCfgTTS(
        uuid="uppercase-txt",
        name=imported.as_posix(),
        dirname=tmp_path.as_posix(),
        basename=imported.name,
        noextname=imported.stem,
        ext="TXT",
        target_dir=(tmp_path / "out").as_posix(),
        cache_folder=(tmp_path / "cache").as_posix(),
        target_language_code="en",
        voice_role="demo",
        tts_type=tts.OPENAI_TTS,
    )
    captured = []
    monkeypatch.setattr(tts, "run", lambda queue_tts, **kwargs: captured.extend(queue_tts))

    DubbingSrt(cfg=cfg)._tts()

    assert [item["text"] for item in captured] == ["First line", "Second line"]
