import json
import sys
from types import ModuleType

import pytest

# Keep this focused parser test independent of the optional GPU import chain.
_original_gpus = sys.modules.get("videotrans.util.gpus")
_gpus = ModuleType("videotrans.util.gpus")
_gpus.whisper_device = lambda **_kwargs: "cpu"
sys.modules["videotrans.util.gpus"] = _gpus
from videotrans.recognition import _crispasr
from videotrans.recognition._crispasr import CPPRecogn
if _original_gpus is None:
    del sys.modules["videotrans.util.gpus"]
else:
    sys.modules["videotrans.util.gpus"] = _original_gpus


@pytest.fixture
def run_crispasr(monkeypatch, tmp_path):
    def run(payload, language="en"):
        recognizer = CPPRecogn.__new__(CPPRecogn)
        recognizer.cache_folder = tmp_path.as_posix()
        recognizer.detect_language = language
        recognizer.model_name = "test-model"
        recognizer.is_cuda = False
        recognizer.is_for_clone = False

        def fake_run(_device, output_base, _cpp_path, _language):
            with open(f"{output_base}.json", "wb") as output:
                output.write(payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8"))

        recognizer._run = fake_run
        monkeypatch.setattr(_crispasr, "whisper_device", lambda **_kwargs: "cpu")
        return recognizer._exec()

    return run


def test_words_only_json_segment_becomes_subtitle_cue(run_crispasr):
    subtitles = run_crispasr(
        {
            "transcription": [
                {
                    "offsets": {"from": 250, "to": 1000},
                    "words": [
                        {"text": "Hello", "offsets": {"from": 250, "to": 600}},
                        {"text": "world", "offsets": {"from": 600, "to": 1000}},
                    ],
                }
            ]
        }
    )

    assert [(cue["text"].strip(), cue["start_time"], cue["end_time"]) for cue in subtitles] == [
        ("Hello world", 250, 1000)
    ]


def test_legacy_tokens_segment_still_becomes_subtitle_cue(run_crispasr):
    subtitles = run_crispasr(
        {
            "transcription": [
                {
                    "text": "Legacy output",
                    "offsets": {"from": 0, "to": 800},
                    "tokens": [
                        {"text": "Legacy", "offsets": {"from": 0, "to": 400}},
                        {"text": "output", "offsets": {"from": 400, "to": 800}},
                    ],
                }
            ]
        }
    )

    assert [cue["text"].strip() for cue in subtitles] == ["Legacy output"]


def test_split_utf8_token_keeps_character_and_time_range(run_crispasr, tmp_path):
    # CrispASR -ojf can write the bytes of 串 in two separate JSON strings.
    payload = """{"transcription": [{
        "text": "あら、串がない", "offsets": {"from": 0, "to": 800},
        "tokens": [
            {"text": "あら、", "offsets": {"from": 0, "to": 200}},
            {"text": "PART1", "offsets": {"from": 200, "to": 300}},
            {"text": "PART2", "offsets": {"from": 300, "to": 400}},
            {"text": "がない", "offsets": {"from": 400, "to": 800}}
        ]
    }]}""".encode("utf-8").replace(b"PART1", b"\xe4\xb8").replace(b"PART2", b"\xb2")

    subtitles = run_crispasr(payload, language="ja")

    assert [cue["text"].strip() for cue in subtitles] == ["あら、串がない"]
    words = json.loads((tmp_path / "words_timestamp.json").read_text(encoding="utf-8"))
    assert words[1] == {"word": "串", "start": 0.2, "end": 0.4}


def test_truncated_token_uses_segment_text_and_word_range(run_crispasr):
    payload = (
        b'{"transcription": [{"text": "caf\\u00e9", "tokens": ['
        b'{"text": "caf", "offsets": {"from": 100, "to": 300}},'
        b'{"text": "\xc3", "offsets": {"from": 300, "to": 500}}]}]}'
    )

    subtitles = run_crispasr(payload)

    assert [(cue["text"].strip(), cue["start_time"], cue["end_time"]) for cue in subtitles] == [
        ("café", 100, 500)
    ]


@pytest.mark.parametrize("words_value", [[], None])
def test_empty_words_fall_back_to_plain_segment_text(run_crispasr, words_value):
    subtitles = run_crispasr(
        {
            "transcription": [
                {
                    "text": "Plain segment",
                    "offsets": {"from": 100, "to": 900},
                    "words": words_value,
                }
            ]
        }
    )

    assert [(cue["text"].strip(), cue["start_time"], cue["end_time"]) for cue in subtitles] == [
        ("Plain segment", 100, 900)
    ]


def test_word_missing_timestamps_falls_back_to_segment_timestamps(run_crispasr):
    subtitles = run_crispasr(
        {
            "transcription": [
                {
                    "text": "Still usable",
                    "offsets": {"from": 1200, "to": 2200},
                    "words": [{"text": "Still"}, {"text": "usable"}],
                }
            ]
        }
    )

    assert [(cue["text"].strip(), cue["start_time"], cue["end_time"]) for cue in subtitles] == [
        ("Still usable", 1200, 2200)
    ]


def test_segment_missing_timestamps_uses_word_range(run_crispasr):
    subtitles = run_crispasr(
        {
            "transcription": [
                {
                    "words": [
                        {"text": "Word", "offsets": {"from": 300, "to": 600}},
                        {"text": "range", "offsets": {"from": 600, "to": 950}},
                    ]
                }
            ]
        }
    )

    assert [(cue["text"].strip(), cue["start_time"], cue["end_time"]) for cue in subtitles] == [
        ("Word range", 300, 950)
    ]
