import pytest

from videotrans.recognition._openairecognapi import OpenaiAPIRecogn


@pytest.mark.parametrize(
    "model_name",
    [
        "whisper-1",
        "gpt-4o-transcribe",
        "gpt-4o-mini-transcribe",
        "gpt-4o-transcribe-diarize",
        "gpt-4o-mini-transcribe-2025-12-15",
    ],
)
def test_retired_openai_stt_models_are_remapped(model_name):
    recognizer = OpenaiAPIRecogn(
        detect_language="en-US",
        model_name=model_name,
        audio_file="source.wav",
    )

    assert recognizer.model_name == "gpt-transcribe"


@pytest.mark.parametrize(
    "model_name",
    [
        "gpt-transcribe",
        "gpt-live-transcribe",
        "custom-transcription-model",
        "my-whisper-1-proxy",
    ],
)
def test_other_openai_stt_models_are_unchanged(model_name):
    recognizer = OpenaiAPIRecogn(
        detect_language="en-US",
        model_name=model_name,
        audio_file="source.wav",
    )

    assert recognizer.model_name == model_name
