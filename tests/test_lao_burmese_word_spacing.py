import pytest

from videotrans.process._stt_utils import resegment, resegment2, resegment_for_spk

# The "words" Whisper returns for these languages: like Thai, Lao and Burmese are
# split at Unicode boundaries, so most pieces are one letter or one vowel/tone mark
PIECES = {
    "lo": [" ", "ສ", "ະ", "ບ", "າ", "ຍ", "ດ", "ີ"],
    "my": [" မ", "င", "်", "္", "ဂ", "လ", "ာ", "ပ", "ါ"],
}
EXPECTED = {"lo": "ສະບາຍດີ", "my": "မင်္ဂလာပါ"}


def _segments(pieces):
    words = [
        {"word": piece, "start": i * 0.1, "end": (i + 1) * 0.1}
        for i, piece in enumerate(pieces)
    ]
    return [{"text": "".join(pieces), "start": 0.0, "end": len(pieces) * 0.1, "words": words}]


@pytest.mark.parametrize("language", ["lo", "my"])
def test_resegment_does_not_space_out_the_letters(language):
    result = resegment(texts=_segments(PIECES[language]), language=language)

    assert [item["text"].strip() for item in result] == [EXPECTED[language]]


@pytest.mark.parametrize("language", ["lo", "my"])
def test_resegment2_does_not_space_out_the_letters(language):
    result = resegment2(
        texts=_segments(PIECES[language]), language=language,
        max_speech_ms=6000, min_speech_ms=1000,
    )

    assert [item["text"] for item in result] == [EXPECTED[language]]


@pytest.mark.parametrize("language", ["lo", "my"])
def test_speaker_resegment_does_not_space_out_the_letters(language, tmp_path):
    words = [
        dict(word, speaker="spk0")
        for word in _segments(PIECES[language])[0]["words"]
        if word["word"].strip()
    ]
    subtitle = tmp_path / "source.srt"

    resegment_for_spk(all_words=words, language=language, subtitle_file=str(subtitle))

    assert subtitle.read_text(encoding="utf-8").splitlines()[2] == EXPECTED[language]
