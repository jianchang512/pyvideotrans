import json
import wave

import pytest

from videotrans.recognition import _audiocpp
from videotrans.recognition._audiocpp import AudiocppRecogn


@pytest.fixture
def audiocpp_recogn(monkeypatch, tmp_path):
    monkeypatch.setattr(_audiocpp, "exec_audiocpp", lambda cmd: None)
    monkeypatch.setattr(_audiocpp, "cpp_device", lambda **kwargs: "cpu")
    monkeypatch.setattr(_audiocpp, "down_file_from_hf", lambda *args, **kwargs: None)

    audio_file = tmp_path / "audio.wav"
    with wave.open(str(audio_file), "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(bytes(2 * 32000))

    def make_recogn(words, *, output="transcription complete\n", is_for_clone=False):
        class FakeProcess:
            def __init__(self, cmd, **kwargs):
                self.stdout = [output]
                assert cmd[cmd.index("--audio") + 1] == audio_file.as_posix()
                words_out = cmd[cmd.index("--words-out") + 1]
                with open(words_out, "w", encoding="utf-8") as words_file:
                    json.dump(words, words_file)

            def wait(self):
                return 0

        monkeypatch.setattr(_audiocpp.subprocess, "Popen", FakeProcess)
        recogn = AudiocppRecogn(
            detect_language="en",
            model_name="nemotron_asr",
            audio_file=audio_file.as_posix(),
            cache_folder=tmp_path.as_posix(),
            is_for_clone=is_for_clone,
        )
        recogn.signal = lambda **kwargs: None
        return recogn

    return make_recogn


@pytest.mark.parametrize(
    "output, expected_progress",
    [
        ("progress index=3 count=10\n", "3/10"),
        ("transcription started\n", None),
    ],
)
def test_words_timestamp_reports_cli_progress(audiocpp_recogn, output, expected_progress):
    recogn = audiocpp_recogn(
        [{"word": "hello", "start_sample": 0, "end_sample": 16000}], output=output
    )
    signals = []
    recogn.signal = lambda **kwargs: signals.append(kwargs["text"])

    result = recogn._words_timestamp("en")

    assert signals
    if expected_progress:
        assert any(expected_progress in text for text in signals)
    assert result


def test_words_timestamp_reports_empty_result(audiocpp_recogn):
    recogn = audiocpp_recogn([])

    with pytest.raises(RuntimeError, match="result is empty"):
        recogn._words_timestamp("en")


@pytest.mark.parametrize("is_for_clone", [False, True])
def test_words_timestamp_uses_consistent_seconds(
    audiocpp_recogn, monkeypatch, is_for_clone
):
    recogn = audiocpp_recogn(
        [
            {"word": "Hello", "start_sample": 8000, "end_sample": 16000},
            {"word": "world.", "start_sample": 16000, "end_sample": 32000},
        ],
        is_for_clone=is_for_clone,
    )
    helper_name = "resegment_for_clone" if is_for_clone else "resegment"
    real_helper = getattr(_audiocpp, helper_name)
    captured = []

    def capture_segment(**kwargs):
        captured.extend(kwargs["texts"])
        return real_helper(**kwargs)

    monkeypatch.setattr(_audiocpp, helper_name, capture_segment)

    subtitles = recogn._words_timestamp("en")

    assert [(item.start_time, item.end_time) for item in subtitles] == [(500, 2000)]
    assert len(captured) == 1
    segment = captured[0]
    assert (segment["start"], segment["end"]) == (0.5, 2.0)
    assert [(word["start"], word["end"]) for word in segment["words"]] == [
        (0.5, 1.0),
        (1.0, 2.0),
    ]
