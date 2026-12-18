import json

import pytest

from videotrans.process import _audio_speakers

DIARIZATIONS = [{"times": [0, 1000], "speaker": "spk0"}]


@pytest.mark.parametrize(
    "contents",
    [b"[", b'{"word":', b"\xff"],
    ids=["truncated-list", "truncated-object", "invalid-utf8"],
)
def test_insert_speaker_words_returns_false_for_unreadable_json(tmp_path, contents):
    words_file = tmp_path / "words_timestamp.json"
    words_file.write_bytes(contents)

    assert _audio_speakers._insert_spk_to_words(words_file, DIARIZATIONS) is False
    assert words_file.read_bytes() == contents


@pytest.mark.parametrize(
    "words_file,diarizations",
    [(None, DIARIZATIONS), ("missing.json", DIARIZATIONS), ("unused.json", [])],
)
def test_insert_speaker_words_rejects_missing_inputs(words_file, diarizations, tmp_path):
    path = tmp_path / words_file if words_file else None

    assert _audio_speakers._insert_spk_to_words(path, diarizations) is False


def test_insert_speaker_words_updates_valid_word_timestamps(tmp_path):
    words_file = tmp_path / "words_timestamp.json"
    words_file.write_text(
        json.dumps([{"word": "hello", "start": 0.0, "end": 0.5}]),
        encoding="utf-8",
    )

    assert _audio_speakers._insert_spk_to_words(words_file, DIARIZATIONS) is True
    assert json.loads(words_file.read_text(encoding="utf-8")) == [
        {"word": "hello", "start": 0.0, "end": 0.5, "speaker": "spk0"}
    ]


def test_nemotron_falls_back_to_subtitle_speakers_for_truncated_words(tmp_path, monkeypatch):
    class Response:
        status_code = 200

        def iter_lines(self, decode_unicode=False):
            assert decode_unicode is True
            yield (
                'data: {"type":"batch.transcription.result","speaker_turns":'
                '[{"start_sample":0,"end_sample":16000,'
                '"speaker_id":"speaker_0"}]}'
            )

    import requests

    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: Response())
    input_file = tmp_path / "audio.wav"
    input_file.write_bytes(b"")
    subtitles_file = tmp_path / "subtitles.json"
    subtitles_file.write_text("[[0, 1000]]", encoding="utf-8")
    words_file = tmp_path / "words_timestamp.json"
    words_file.write_text("[", encoding="utf-8")
    speaker_file = tmp_path / "speaker.json"

    result = _audio_speakers.nemo3diar_speakers(
        input_file=input_file,
        subtitles_file=subtitles_file,
        speak_file=speaker_file,
        words_file=words_file,
        audiocpp_api_endpoint="http://unused.invalid",
    )

    assert result == (True, None)
    assert json.loads(speaker_file.read_text(encoding="utf-8")) == ["spk0"]
