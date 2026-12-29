import json
import wave
from types import SimpleNamespace

import pytest

from videotrans.process._stt_utils import resegment, resegment_for_spk
from videotrans.recognition import _audiocpp, _elevenlabs
from videotrans.recognition._audiocpp import AudiocppRecogn
from videotrans.recognition._elevenlabs import ElevenLabsRecogn

# "words" without a leading space, as engines return them; faster-whisper also cuts numbers apart
CASES = [
    (["我们", "20", "24", "年", "有", "3", ".", "5", "万人", "。"], "我们2024年有3.5万人。"),
    (["今日は", "12", "月", "です", "。"], "今日は12月です。"),
    (["ว", "ั", "นน", "ี้"], "วันนี้"),
    (["ສະບາຍ", "ດີ"], "ສະບາຍດີ"),
    (["မင်္ဂလာ", "ပါ"], "မင်္ဂလာပါ"),
    (["សួស្តី", "អ្នក"], "សួស្តីអ្នក"),
    (["我", "用", "iPhone", "拍", "照", "。"], "我用 iPhone 拍照。"),
    # languages with spaces stay as they are
    (["Thank", "you", "very", "much"], "Thank you very much"),
    (["안녕", "하세요"], "안녕 하세요"),
    (["Это", "10", "000", "раз"], "Это 10 000 раз"),
]


def _words(pieces, speaker="spk0", offset=0.0):
    return [
        {"word": piece, "start": offset + i * 0.2, "end": offset + (i + 1) * 0.2, "speaker": speaker}
        for i, piece in enumerate(pieces)
    ]


def _speaker_cues(words, tmp_path):
    subtitle = tmp_path / "source.srt"
    resegment_for_spk(all_words=words, language="auto", subtitle_file=str(subtitle))
    return [block.split("\n", 2)[2] for block in subtitle.read_text(encoding="utf-8").split("\n\n")]


@pytest.mark.parametrize(("pieces", "expected"), CASES)
def test_resegment_for_spk(pieces, expected, tmp_path):
    assert _speaker_cues(_words(pieces), tmp_path) == [expected]


@pytest.mark.parametrize(("pieces", "expected"), CASES)
def test_resegment(pieces, expected):
    segments = [{"text": "".join(pieces), "start": 0.0, "end": 2.0, "words": _words(pieces)}]

    result = resegment(texts=segments, language="auto")

    assert [item["text"].strip() for item in result] == [expected]


def test_two_languages_in_one_recording(tmp_path):
    words = _words(["Thank", "you."]) + _words(["谢", "谢", "。"], speaker="spk1", offset=5.0)

    assert _speaker_cues(words, tmp_path) == ["Thank you.", "谢谢。"]


def test_elevenlabs_auto_language(monkeypatch, tmp_path):
    words = [SimpleNamespace(type="word", text=text, start=i * 0.2, end=(i + 1) * 0.2)
             for i, text in enumerate("今天很好")]
    client = SimpleNamespace(speech_to_text=SimpleNamespace(convert=lambda **_: SimpleNamespace(words=words)))
    monkeypatch.setattr(_elevenlabs, "ElevenLabs", lambda **_: client)
    monkeypatch.setattr(_elevenlabs.httpx, "Client", lambda **_: object())
    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"")
    recogn = ElevenLabsRecogn.__new__(ElevenLabsRecogn)
    recogn.uuid = None
    recogn.audio_file = str(audio_file)
    recogn.cache_folder = str(tmp_path)
    recogn.detect_language = "auto"
    recogn.model_name = "scribe_v1"
    recogn.proxy_str = None

    assert [item["text"].strip() for item in recogn._exec()] == ["今天很好"]


def test_audiocpp_auto_language(monkeypatch, tmp_path):
    audio_file = tmp_path / "audio.wav"
    with wave.open(str(audio_file), "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(bytes(2 * 32000))

    class FakeProcess:
        def __init__(self, cmd, **_):
            self.stdout = []
            words = [{"word": text, "start_sample": i * 3200, "end_sample": (i + 1) * 3200}
                     for i, text in enumerate("今天很好")]
            with open(cmd[cmd.index("--words-out") + 1], "w", encoding="utf-8") as file:
                json.dump(words, file)

        def wait(self):
            return 0

    monkeypatch.setattr(_audiocpp, "exec_audiocpp", lambda cmd: None)
    monkeypatch.setattr(_audiocpp, "cpp_device", lambda **_: "cpu")
    monkeypatch.setattr(_audiocpp, "down_file_from_hf", lambda *a, **k: None)
    monkeypatch.setattr(_audiocpp.subprocess, "Popen", FakeProcess)
    recogn = AudiocppRecogn(detect_language="auto", model_name="nemotron_asr",
                            audio_file=audio_file.as_posix(), cache_folder=tmp_path.as_posix())
    recogn.signal = lambda **_: None

    assert [item["text"].strip() for item in recogn._exec()] == ["今天很好"]
