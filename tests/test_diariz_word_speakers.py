import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from videotrans.task._stage_diariz import DiarizMixin
from videotrans.task.speech2text import SpeechToText

CALLERS = (DiarizMixin.diariz, SpeechToText.diariz)


class DiarizTask:
    should_dubbing = True
    do_diarize = True
    max_speakers = 2

    def __init__(self, tmp_path, words_after_diariz):
        self.cfg = SimpleNamespace(
            cache_folder=str(tmp_path),
            detect_language="en-US",
            enable_diariz=True,
            shibie_audio=str(tmp_path / "audio.wav"),
            source_sub=str(tmp_path / "source.srt"),
            target_sub=str(tmp_path / "target.srt"),
        )
        self.source_srt_list = []
        words_file = Path(self.cfg.cache_folder) / "words_timestamp.json"
        words_file.write_text(json.dumps(words_after_diariz), encoding="utf-8")

    def _exit(self):
        return False

    def _diariz_common(self, *_args):
        return None


@pytest.mark.parametrize("caller", CALLERS)
@pytest.mark.parametrize(
    "words",
    (
        [],
        [{"word": "Hello", "start": 0, "end": 0.4}],
        [{"word": "Hello", "start": 0, "end": 0.4, "speaker": None}],
        [{"word": "Hello", "start": 0, "end": 0.4, "speaker": ""}],
        [
            {"word": "Hello", "start": 0, "end": 0.4, "speaker": "spk0"},
            {"word": "world", "start": 0.5, "end": 0.9},
        ],
        {"word": "Hello", "start": 0, "end": 0.4, "speaker": "spk0"},
    ),
)
def test_failed_diarization_does_not_resegment_unlabelled_words(tmp_path, caller, words):
    task = DiarizTask(tmp_path, words)

    caller(task)

    assert not (tmp_path / "speaker.json").exists()


@pytest.mark.parametrize("caller", CALLERS)
def test_successful_word_diarization_still_resegments(tmp_path, caller):
    words = [
        {"word": "Hello", "start": 0, "end": 0.4, "speaker": "spk0"},
        {"word": "world", "start": 0.5, "end": 0.9, "speaker": "spk1"},
    ]
    task = DiarizTask(tmp_path, words)

    caller(task)

    assert json.loads((tmp_path / "speaker.json").read_text(encoding="utf-8")) == ["spk0", "spk1"]
    assert len(task.source_srt_list) == 2
