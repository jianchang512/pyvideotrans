import json

import pytest

from videotrans.process._audio_speakers import (
    _insert_spk_to_words,
    _merge_speaker,
    _normalize_diarizations,
)
from videotrans.process._stt_utils import resegment_for_spk

DIARIZATIONS = [
    {"times": [0, 1000], "speaker": "spk0"},
    {"times": [1200, 2000], "speaker": "spk1"},
]


@pytest.mark.parametrize(
    ("word", "speakers"),
    [
        ({"word": "inside", "start": 0.2, "end": 0.4}, {"spk0"}),
        ({"word": "previous", "start": 1.02, "end": 1.08}, {"spk0"}),
        ({"word": "next", "start": 1.12, "end": 1.18}, {"spk1"}),
        ({"word": "tie", "start": 1.08, "end": 1.12}, {"spk0", "spk1"}),
        ({"word": "point", "start": 1.1, "end": 1.1}, {"spk0", "spk1"}),
    ],
)
def test_word_without_overlap_uses_nearest_diarization(word, speakers):
    assert _merge_speaker([word], DIARIZATIONS)[0]["speaker"] in speakers


@pytest.mark.parametrize(
    ("word", "speaker"),
    [
        ({"word": "before-near", "start": -0.2, "end": -0.1}, "spk0"),
        ({"word": "before-far", "start": -1.0, "end": -0.9}, "unknown"),
        ({"word": "after-near", "start": 2.1, "end": 2.2}, "spk1"),
        ({"word": "after-far", "start": 2.6, "end": 2.7}, "unknown"),
    ],
)
def test_outer_gap_respects_maximum_distance(word, speaker):
    merged = _merge_speaker([word], DIARIZATIONS, default_speaker="unknown")

    assert merged[0]["speaker"] == speaker


def test_nested_turn_fallback_uses_skipped_turn_with_latest_end():
    diarizations = [
        {"times": [0, 10000], "speaker": "outer"},
        {"times": [2000, 3000], "speaker": "nested"},
    ]
    word = {"word": "after", "start": 10.1, "end": 10.2}

    assert _merge_speaker([word], diarizations)[0]["speaker"] == "outer"


def test_gap_beyond_tolerance_keeps_requested_default_speaker():
    word = {"word": "far-gap", "start": 2.6, "end": 2.7}

    merged = _merge_speaker([word], DIARIZATIONS, default_speaker="unknown")

    assert merged[0]["speaker"] == "unknown"
    assert _merge_speaker([word], DIARIZATIONS, max_gap_s=1.0)[0]["speaker"] == "spk1"


def test_short_turn_is_ignored_as_fallback_candidate():
    diarizations = [
        {"times": [0, 1000], "speaker": "previous"},
        {"times": [1300, 1400], "speaker": "blip"},
    ]
    word = {"word": "gap", "start": 1.15, "end": 1.2}

    assert _merge_speaker([word], diarizations)[0]["speaker"] == "previous"


def test_ended_short_turn_is_ignored_as_fallback_candidate():
    diarizations = [
        {"times": [0, 1000], "speaker": "previous"},
        {"times": [1200, 1300], "speaker": "blip"},
    ]
    word = {"word": "after", "start": 1.4, "end": 1.45}

    assert _merge_speaker([word], diarizations)[0]["speaker"] == "previous"


def test_short_turn_is_skipped_when_looking_for_next_fallback_candidate():
    diarizations = [
        {"times": [100, 200], "speaker": "blip"},
        {"times": [300, 1000], "speaker": "next"},
    ]
    word = {"word": "before", "start": -0.05, "end": 0.0}

    assert _merge_speaker([word], diarizations)[0]["speaker"] == "next"


def test_only_short_fallback_candidates_keep_default_speaker():
    diarizations = [{"times": [1000, 1100], "speaker": "blip"}]
    word = {"word": "after", "start": 1.2, "end": 1.3}

    merged = _merge_speaker([word], diarizations, default_speaker="unknown")

    assert merged[0]["speaker"] == "unknown"


def test_short_turn_still_labels_overlapping_word():
    diarizations = [{"times": [1000, 1100], "speaker": "blip"}]
    word = {"word": "overlap", "start": 1.02, "end": 1.08}

    assert _merge_speaker([word], diarizations)[0]["speaker"] == "blip"


def test_empty_diarization_keeps_requested_default_speaker():
    words = [{"word": "hello", "start": 0.0, "end": 0.2}]

    assert _merge_speaker(words, [], default_speaker="unknown")[0]["speaker"] == "unknown"


def test_gap_word_does_not_create_phantom_speaker_during_resegmentation(tmp_path):
    raw_diarizations = [
        {"start": 0.0, "end": 1.0, "speaker": "SPEAKER_A"},
        {"start": 1.2, "end": 2.0, "speaker": "SPEAKER_B"},
    ]
    words = [
        {"word": "Hello", "start": 0.7, "end": 0.95},
        {"word": "there", "start": 1.05, "end": 1.15},
        {"word": "friend", "start": 1.25, "end": 1.55},
    ]
    words_file = tmp_path / "words_timestamp.json"
    subtitle_file = tmp_path / "source.srt"
    speaker_file = tmp_path / "speaker.json"
    words_file.write_text(json.dumps(words), encoding="utf-8")

    diarizations = _normalize_diarizations(raw_diarizations)
    assert _insert_spk_to_words(words_file, diarizations) is True
    merged = json.loads(words_file.read_text(encoding="utf-8"))
    resegment_for_spk(
        all_words=merged,
        language="en",
        max_speech_ms=6000,
        min_speech_ms=3000,
        subtitle_file=subtitle_file,
        speaker_file=speaker_file,
    )

    assert json.loads(speaker_file.read_text(encoding="utf-8")) == ["spk0", "spk1"]
    assert [word["speaker"] for word in merged] == ["spk0", "spk0", "spk1"]
