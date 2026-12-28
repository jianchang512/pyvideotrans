import shutil
from pathlib import Path

import pytest

from videotrans import tts
from videotrans.configure.config import app_cfg, params, settings
from videotrans.task import _stage_dubbing
from videotrans.task.taskcfg import TaskCfgVTT
from videotrans.task.trans_create import TransCreate
from videotrans.util.help_misc import vail_file

# (time, spoken text, translation) of each line
LINES = [
    ("00:00:00,500 --> 00:00:02,000", "有12把椅子。", "There are 12 chairs."),
    ("00:00:02,500 --> 00:00:04,000", "下午3点见！", "See you at 3 pm!"),
]


@pytest.fixture(autouse=True)
def _app(monkeypatch, tmp_path):
    # print progress messages instead of sending them to the GUI
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(app_cfg, "stoped_uuid_set", set())
    # every line is dubbed with voice_role
    monkeypatch.setattr(app_cfg, "line_roles", {})
    # the cache that _tts() shares between tasks
    cache = tmp_path / "dubbing_cache"
    cache.mkdir()
    monkeypatch.setattr(_stage_dubbing, "DUBBING_CACHE", cache.as_posix())
    monkeypatch.setattr(settings, "normal_text", False)


@pytest.fixture
def tts_calls(monkeypatch):
    """Stands in for the TTS channel and returns the lines it dubbed, per task"""
    calls = []

    def run_tts(*, queue_tts, language, **kwargs):
        dubbed = []
        for it in queue_tts:
            # like the channels, a line whose wav is already there is skipped
            if vail_file(it["filename"]):
                continue
            # like TTS._cleantts, Chinese and English text is normalized first when the
            # setting is on, so the audio says something else
            normalized = bool(settings.get("normal_text")) and language.lower().split("-")[0] in ("zh", "en")
            Path(it["filename"]).write_bytes(f"{normalized}: {it['text']}".encode())
            dubbed.append(it["line"])
        calls.append(dubbed)

    monkeypatch.setattr(_stage_dubbing, "run_tts", run_tts)
    return calls


def _srt(times, texts):
    return "\n".join(
        f"{i}\n{t}\n{text}\n" for i, (t, text) in enumerate(zip(times, texts), 1)
    )


def _dub(tmp_path, target_language_code, source_language_code="zh-cn"):
    """Starts the video as the main window does; returns the audio of each line"""
    trk = TransCreate(
        cfg=TaskCfgVTT(
            name=(tmp_path / "video.mp4").as_posix(),
            noextname="video",
            uuid="video-uuid",
            target_dir=(tmp_path / "out").as_posix(),
            cache_folder=(tmp_path / "tmp").as_posix(),
            source_language_code=source_language_code,
            target_language_code=target_language_code,
            voice_role="alloy",
            tts_type=tts.OPENAI_TTS,
            clear_cache=True,
        )
    )
    Path(trk.cfg.target_dir).mkdir(parents=True, exist_ok=True)
    Path(trk.cfg.cache_folder).mkdir(parents=True, exist_ok=True)
    times = [it[0] for it in LINES]
    source = _srt(times, [it[1] for it in LINES])
    Path(trk.cfg.source_sub).write_text(source, encoding="utf-8")
    target = _srt(times, [it[2] for it in LINES])
    Path(trk.cfg.target_sub).write_text(target, encoding="utf-8")
    trk.dubbing()
    audio = [Path(it["filename"]).read_bytes() for it in trk.queue_tts]
    # a finished task deletes its folder
    shutil.rmtree(trk.cfg.cache_folder)
    return audio


def _cache_files():
    return sorted(p.name for p in Path(_stage_dubbing.DUBBING_CACHE).iterdir())


@pytest.mark.parametrize(
    "target, source",
    [
        pytest.param("en", "zh-cn", id="en"),
        pytest.param("zh-cn", "en", id="zh-cn"),
        pytest.param("zh-tw", "en", id="zh-tw"),
        # tts.run() lowercases the code before the channel normalizes the text
        pytest.param("ZH-CN", "en", id="upper-case-code"),
    ],
)
def test_turning_text_normalization_on_or_off_dubs_the_video_again(
    monkeypatch, tmp_path, tts_calls, target, source
):
    plain = _dub(tmp_path, target, source)
    assert all(audio.startswith(b"False: ") for audio in plain)

    monkeypatch.setattr(settings, "normal_text", True)
    normalized = _dub(tmp_path, target, source)
    assert all(audio.startswith(b"True: ") for audio in normalized)

    # each setting keeps its own cache, so going back uses it again
    monkeypatch.setattr(settings, "normal_text", False)
    assert _dub(tmp_path, target, source) == plain
    monkeypatch.setattr(settings, "normal_text", True)
    assert _dub(tmp_path, target, source) == normalized
    assert tts_calls == [[1, 2], [1, 2], [], []]
    assert len(_cache_files()) == 4


def test_normalization_off_keeps_the_cache_key_used_before(monkeypatch, tmp_path, tts_calls):
    # lines cached before the setting was in the key are still used while it is off
    monkeypatch.setattr(_stage_dubbing, "settings", _SettingsWithoutNormalText())
    _dub(tmp_path, "en")
    before = _cache_files()
    monkeypatch.setattr(_stage_dubbing, "settings", settings)
    _dub(tmp_path, "en")
    assert _cache_files() == before
    assert tts_calls == [[1, 2], []]


@pytest.mark.parametrize("suffix", ["-normal_text", "normal_text:"])
def test_instructions_that_name_the_setting_do_not_share_its_cache(monkeypatch, tmp_path, tts_calls, suffix):
    # the instructions of the channel are typed by the user and are in the key too
    monkeypatch.setitem(params, "openaitts_instructions", f"Speak slowly{suffix}")
    _dub(tmp_path, "en")
    monkeypatch.setitem(params, "openaitts_instructions", "Speak slowly")
    monkeypatch.setattr(settings, "normal_text", True)
    audio = _dub(tmp_path, "en")
    assert all(it.startswith(b"True: ") for it in audio)
    assert tts_calls == [[1, 2], [1, 2]]


def test_languages_that_are_not_normalized_keep_their_cache(monkeypatch, tmp_path, tts_calls):
    _dub(tmp_path, "ja")
    before = _cache_files()
    monkeypatch.setattr(settings, "normal_text", True)
    _dub(tmp_path, "ja")
    assert _cache_files() == before
    assert tts_calls == [[1, 2], []]


class _SettingsWithoutNormalText:
    """The settings as the cache key read them before: normal_text is never looked at"""

    def get(self, key, default=None):
        if key == "normal_text":
            return default
        return settings.get(key, default)

    def __getitem__(self, key):
        return settings[key]
