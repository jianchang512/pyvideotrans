"""OpenAI recognition request formats and SrtItem mapping. HTTP is mocked."""
from unittest.mock import MagicMock, patch

import pytest

from videotrans.configure.config import params
from videotrans.recognition import _openairecognapi
from videotrans.recognition._openairecognapi import OpenaiAPIRecogn, _verbose_json_model


def _clips(tmp_path, n=2):
    raws = []
    for i in range(n):
        audio = tmp_path / f"audio_{i}.wav"
        audio.write_bytes(b"RIFF" + bytes(2048))
        raws.append(
            {
                "line": i + 1,
                "text": "",
                "start_time": i * 1000,
                "end_time": i * 1000 + 900,
                "startraw": "",
                "endraw": "",
                "time": "",
                "filename": str(audio),
            }
        )
    return raws


@pytest.fixture
def openai_params():
    keys = (
        "openairecognapi_api",
        "openairecognapi_key",
        "openairecognapi_prompt",
    )
    old = {key: params.get(key, "") for key in keys}
    params["openairecognapi_api"] = "https://api.openai.com/v1"
    params["openairecognapi_key"] = "sk_test_x"
    params["openairecognapi_prompt"] = ""
    yield
    for key, value in old.items():
        params[key] = value


def _run(
    tmp_path,
    model,
    create,
    api_url="https://api.openai.com/v1",
    clips=2,
    detect_language="en-US",
):
    source = tmp_path / "source.wav"
    source.write_bytes(b"RIFF" + bytes(2048))
    params["openairecognapi_api"] = api_url
    rec = OpenaiAPIRecogn(
        detect_language=detect_language,
        model_name=model,
        audio_file=str(source),
    )

    def fake_runffmpeg(command):
        output = _openairecognapi.Path(command[-1])
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(b"ID3")
        return True

    with (
        patch.object(OpenaiAPIRecogn, "cut_audio", return_value=_clips(tmp_path, clips)),
        patch.object(OpenaiAPIRecogn, "_exit", return_value=False),
        patch.object(_openairecognapi.config, "TEMP_DIR", str(tmp_path)),
        patch.object(_openairecognapi, "runffmpeg", side_effect=fake_runffmpeg),
        patch.object(_openairecognapi, "OpenAI") as openai_cls,
    ):
        openai_cls.return_value.audio.transcriptions.create.side_effect = create
        result = rec._exec()
    return result, openai_cls


class TestOpenaiRecognFormats:
    @pytest.mark.parametrize(
        "model",
        [
            pytest.param("whisper-1", id="exec"),
            pytest.param("gpt-4o-mini-transcribe", id="third-api"),
            pytest.param("gpt-4o-transcribe-diarize", id="diarize"),
        ],
    )
    @pytest.mark.parametrize(
        "detect_language, expected_language",
        [
            pytest.param("", None, id="unset"),
            pytest.param("auto", None, id="auto"),
            pytest.param("AUTO", None, id="uppercase-auto"),
            pytest.param("zh-cn", "zh", id="regional"),
            pytest.param("en", "en", id="en"),
        ],
    )
    def test_language_request_argument(
        self, tmp_path, openai_params, model, detect_language, expected_language
    ):
        if model == "whisper-1":
            response = MagicMock(
                segments=[MagicMock(start=0.0, end=1.0, text="text")]
            )
        elif model == "gpt-4o-transcribe-diarize":
            response = MagicMock(
                segments=[
                    MagicMock(start=0.0, end=1.0, text="text", speaker="A")
                ]
            )
        else:
            response = MagicMock(text="text")
        create = MagicMock(return_value=response)

        _run(
            tmp_path,
            model,
            create,
            clips=1,
            detect_language=detect_language,
        )

        assert create.call_count == 1
        kwargs = create.call_args.kwargs
        if expected_language is None:
            assert "language" not in kwargs
        else:
            assert kwargs["language"] == expected_language

    @pytest.mark.parametrize(
        "model",
        [
            "gpt-4o-transcribe",
            "gpt-4o-mini-transcribe",
            "gpt-4o-mini-transcribe-2025-12-15",
            "gpt-transcribe",
        ],
    )
    def test_non_whisper_models_use_chunked_json(
        self, tmp_path, openai_params, model
    ):
        create = MagicMock(
            side_effect=[MagicMock(text="first"), MagicMock(text="second")]
        )
        result, _ = _run(tmp_path, model, create)

        assert create.call_count == 2
        for call in create.call_args_list:
            assert call.kwargs["response_format"] == "json"
            assert "timestamp_granularities" not in call.kwargs
        assert [item["text"] for item in result] == ["first", "second"]

    def test_whisper_uses_verbose_json_segments(self, tmp_path, openai_params):
        segments = [
            MagicMock(start=0.25, end=1.5, text="first"),
            MagicMock(start=1.5, end=2.75, text="second"),
        ]
        create = MagicMock(return_value=MagicMock(segments=segments))
        result, _ = _run(tmp_path, "whisper-1", create)

        assert create.call_count == 1
        call = create.call_args.kwargs
        assert call["response_format"] == "verbose_json"
        assert call["timestamp_granularities"] == ["segment"]
        assert [item["text"] for item in result] == ["first", "second"]
        assert [(item["start_time"], item["end_time"]) for item in result] == [
            (250, 1500),
            (1500, 2750),
        ]

    def test_diarize_model_keeps_diarized_json(self, tmp_path, openai_params):
        segment = MagicMock(start=0.0, end=1.0, text="speaker text", speaker="A")
        create = MagicMock(return_value=MagicMock(segments=[segment]))
        result, _ = _run(tmp_path, "gpt-4o-transcribe-diarize", create)

        assert create.call_count == 1
        call = create.call_args.kwargs
        assert call["response_format"] == "diarized_json"
        assert call["chunking_strategy"] == "auto"
        assert result[0]["text"] == "speaker text"

    def test_third_party_gpt4o_model_still_uses_json(
        self, tmp_path, openai_params
    ):
        create = MagicMock(
            side_effect=[MagicMock(text="first"), MagicMock(text="second")]
        )
        result, _ = _run(
            tmp_path,
            "gpt-4o-transcribe",
            create,
            api_url="https://example.com/v1",
        )

        assert create.call_count == 2
        assert all(
            call.kwargs["response_format"] == "json"
            and "timestamp_granularities" not in call.kwargs
            for call in create.call_args_list
        )
        assert [item["text"] for item in result] == ["first", "second"]

    @pytest.mark.parametrize(
        "model, expected",
        [
            ("whisper-1", True),
            ("WHISPER-1", True),
            ("gpt-4o-transcribe", False),
            ("gpt-transcribe", False),
            ("", False),
            (None, False),
        ],
    )
    def test_verbose_json_model(self, model, expected):
        assert _verbose_json_model(model) is expected
