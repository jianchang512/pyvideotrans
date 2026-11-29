import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock

import pytest


@pytest.mark.parametrize(
    "text, expected",
    [
        ("[0.4][S01]Hello.[1.4][1.5][S02] World! [2.4]", "Hello. World!"),
        ("  Plain transcript. \n", "Plain transcript."),
        ("", ""),
        (" \n ", ""),
    ],
)
def test_chunk_text_preserves_vad_times(monkeypatch, tmp_path, text, expected):
    root = Path(__file__).resolve().parents[1] / "videotrans"
    for name in (
        "torch",
        "transformers",
        "videotrans.configure.config",
        "videotrans.process._stt_utils",
        "videotrans.util._srt_parse",
    ):
        monkeypatch.setitem(sys.modules, name, MagicMock())

    # Load the real parser without the package's model imports.
    name = "videotrans.moss_transcribe_diarize.transcript_parser"
    spec = importlib.util.spec_from_file_location(
        name, root / "moss_transcribe_diarize" / "transcript_parser.py"
    )
    parser = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, parser)
    spec.loader.exec_module(parser)
    package = ModuleType("videotrans.moss_transcribe_diarize")
    package.parse_transcript = parser.parse_transcript
    monkeypatch.setitem(sys.modules, package.__name__, package)
    inference = MagicMock()
    inference.generate_transcription.side_effect = [
        {"text": text},
        {"text": "[0.0][S01]Next chunk.[0.5]"},
    ]
    monkeypatch.setitem(sys.modules, package.__name__ + ".inference_utils", inference)

    spec = importlib.util.spec_from_file_location(
        "stt_mossasr", root / "process" / "stt_mossasr.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    chunks = [
        {"filename": "first.wav", "start_time": 5400000, "end_time": 5403000},
        {"filename": "second.wav", "start_time": 5404000, "end_time": 5406000},
    ]
    chunk_file = tmp_path / "chunks.json"
    chunk_file.write_text(json.dumps(chunks), encoding="utf-8")

    result, error = module.mosstrans_asr(cut_audio_list=str(chunk_file))

    assert error is None
    assert result == [dict(chunks[0], text=expected), dict(chunks[1], text="Next chunk.")]
    assert inference.generate_transcription.call_count == 2
