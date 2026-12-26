import io
import json

import pytest

from videotrans.process._audio_speakers import _insert_spk_to_words
from videotrans.process._stt_utils import resegment, resegment_for_spk

# (word, start, end) in seconds: a question, and the answer of another person
WORDS = [
    ("Where", 0.5, 0.8),
    ("were", 0.8, 1.0),
    ("you?", 1.0, 1.5),
    ("At", 1.55, 1.7),
    ("the", 1.7, 1.9),
    ("station.", 1.9, 2.6),
]
SPEAKERS = [
    {"times": [0, 1520], "speaker": "spk0"},
    {"times": [1530, 4000], "speaker": "spk1"},
]


@pytest.fixture(
    autouse=True,
    params=["cp1252", "cp932", "gbk"],
    ids=["western", "japanese", "chinese"],
)
def windows(request, monkeypatch):
    """On Windows, a text file without an encoding gets the code page of the system
    language in the main process, where the online channels, CrispASR and some
    models of Audio.cpp split the words into subtitles"""
    page = request.param
    monkeypatch.setattr(io, "text_encoding", lambda encoding, *args: encoding or page)


@pytest.fixture
def words_file(tmp_path):
    return tmp_path / "words_timestamp.json"


def _recognized(words_file):
    words = [{"word": word, "start": s, "end": e} for word, s, e in WORDS]
    texts = [{"text": "", "start": 0.5, "end": 2.6, "words": words}]
    return resegment(texts=texts, language="en", words_file=words_file)


def test_words_are_saved_during_the_recognition(words_file):
    lines = _recognized(words_file)

    text = [it["text"].strip() for it in lines]
    assert text == ["Where were you? At the station."]


def test_speakers_are_separated_by_word(tmp_path, words_file):
    _recognized(words_file)

    # adds the speaker to each word; False if the words can't be read, then each
    # subtitle gets one speaker
    assert _insert_spk_to_words(words_file, SPEAKERS) is True
    resegment_for_spk(
        all_words=json.loads(words_file.read_text(encoding="utf-8")),
        subtitle_file=tmp_path / "en.srt",
        speaker_file=tmp_path / "speaker.json",
    )
    speakers = json.loads((tmp_path / "speaker.json").read_text(encoding="utf-8"))
    assert speakers == ["spk0", "spk1"]
