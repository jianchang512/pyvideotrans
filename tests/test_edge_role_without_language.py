import asyncio
from pathlib import Path

import pytest

pytest.importorskip("edge_tts")

from videotrans.tts import _edgetts
from videotrans.util.help_role import get_edge_rolelist


@pytest.mark.parametrize("language", [None, ""])
@pytest.mark.parametrize(
    ("role", "voice"),
    [
        ("zh-CN-YunyangNeural", "zh-CN-YunyangNeural"),
        ("Yunyang(Male/CN)", "zh-CN-YunyangNeural"),
        ("en-US-GuyNeural", "en-US-GuyNeural"),
    ],
)
def test_role_is_found_without_a_language(role, voice, language):
    assert get_edge_rolelist(role, language) == voice


def test_unknown_role_without_a_language():
    assert get_edge_rolelist("no-such-voice") is None


def test_language_still_limits_the_role():
    assert get_edge_rolelist("zh-CN-YunyangNeural", "zh-cn") == "zh-CN-YunyangNeural"
    assert get_edge_rolelist("zh-CN-YunyangNeural", "en") is None


def test_no_role_returns_all_voices():
    voices = get_edge_rolelist()

    assert voices["zh"]["Yunyang(Male/CN)"] == "zh-CN-YunyangNeural"


@pytest.mark.parametrize("cues", [1, 2])
def test_dubbing_without_a_target_language(cues, tmp_path, monkeypatch):
    # cli.py --task tts --name zw.srt --voice_role zh-CN-YunyangNeural
    voices = []

    async def save(communicate, mp3_path):
        voices.append(communicate.tts_config.voice)
        Path(mp3_path).write_bytes(b"audio")

    monkeypatch.setattr(_edgetts, "_save_atomic", save)
    dubbing = object.__new__(_edgetts.EdgeTTS)
    dubbing.language = ""
    dubbing.rate, dubbing.volume, dubbing.pitch = "+0%", "+0%", "+0Hz"
    dubbing.queue_tts = [
        {"text": f"字幕{i}", "role": "zh-CN-YunyangNeural", "filename": str(tmp_path / f"{i}.wav")}
        for i in range(cues)
    ]
    monkeypatch.setattr(_edgetts.EdgeTTS, "_exit", lambda self: False)
    monkeypatch.setattr(_edgetts.EdgeTTS, "signal", lambda self, **kwargs: None)
    monkeypatch.setattr(_edgetts.EdgeTTS, "convert_to_wav", lambda self, mp3_path, wav_path: None)

    asyncio.run(dubbing._exec())

    assert len(voices) == cues
    assert all("YunyangNeural" in voice for voice in voices)
