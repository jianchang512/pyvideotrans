import json

import pytest

from videotrans.recognition import _audiocpp
from videotrans.recognition._audiocpp import AudiocppRecogn


@pytest.mark.parametrize(
    "output, expected_progress",
    [
        ("progress index=3 count=10\n", "3/10"),
        ("transcription started\n", None),
    ],
)
def test_words_timestamp_reports_cli_progress(
    monkeypatch, tmp_path, output, expected_progress
):
    monkeypatch.setattr(_audiocpp, "exec_audiocpp", lambda cmd: None)
    monkeypatch.setattr(_audiocpp, "cpp_device", lambda **kwargs: "cpu")
    monkeypatch.setattr(_audiocpp, "down_file_from_hf", lambda *args, **kwargs: None)

    class FakeProcess:
        def __init__(self, cmd, **kwargs):
            self.stdout = [output]
            words_out = cmd[cmd.index("--words-out") + 1]
            with open(words_out, "w", encoding="utf-8") as words_file:
                json.dump(
                    [{"word": "hello", "start_sample": 0, "end_sample": 16000}],
                    words_file,
                )

        def wait(self):
            return 0

    monkeypatch.setattr(_audiocpp.subprocess, "Popen", FakeProcess)

    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"")
    recogn = AudiocppRecogn(
        detect_language="en",
        model_name="nemotron_asr",
        audio_file=audio_file.as_posix(),
        cache_folder=tmp_path.as_posix(),
    )
    signals = []
    recogn.signal = lambda **kwargs: signals.append(kwargs["text"])

    result = recogn._words_timestamp("en")

    assert signals
    if expected_progress:
        assert any(expected_progress in text for text in signals)
    assert result
