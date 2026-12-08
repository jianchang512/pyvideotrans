import json
from pathlib import Path

import pytest

from videotrans.recognition import _crispasr
from videotrans.recognition._crispasr import CPPRecogn


@pytest.mark.parametrize("word_key", ["words", "tokens"])
def test_exec_accepts_crispasr_word_timestamp_keys(monkeypatch, tmp_path, word_key):
    word = {"text": "hello", "offsets": {"from": 100, "to": 600}}
    output = {
        "transcription": [
            {
                "text": "hello",
                "offsets": {"from": 100, "to": 600},
                word_key: [word],
            }
        ]
    }

    def write_output(_self, _device, subtitle_path, _cpp_path, _language):
        Path(f"{subtitle_path}.json").write_text(json.dumps(output), encoding="utf-8")

    monkeypatch.setattr(CPPRecogn, "_run", write_output)
    monkeypatch.setattr(_crispasr, "whisper_device", lambda **_kwargs: "cpu")
    monkeypatch.setattr(
        _crispasr,
        "_resegment",
        lambda texts, _language, _max_speech, _min_speech, logs_file: texts,
    )

    recognizer = CPPRecogn(
        detect_language="en",
        model_name="cohere-transcribe-2.0-nano",
        audio_file="audio.wav",
        cache_folder=str(tmp_path),
    )

    assert recognizer._exec() == [
        {
            "text": "hello",
            "start": 0.1,
            "end": 0.6,
            "words": [{"word": "hello", "start": 0.1, "end": 0.6}],
        }
    ]
