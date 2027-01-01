import pytest

from videotrans.configure.config import settings
from videotrans.process._stt_utils import resegment, resegment_for_spk
from videotrans.recognition._base import BaseRecogn

# Two Whisper segments that are short enough to share one cue
CASES = [
    ("en", [[" I", " think", " so."], [" Yeah."]], "I think so. Yeah."),
    # other engines return the words without spaces
    ("en", [["I", "think", "so."], ["Yeah."]], "I think so. Yeah."),
    # auto leaves the choice to the text
    ("auto", [[" I", " think", " so."], [" Yeah."]], "I think so. Yeah."),
    # Chinese keeps the one space that marks where a segment ended
    ("zh", [["我", "想", "是。"], ["好。"]], "我想是。 好。"),
]


def _segments(pieces):
    result, start = [], 0.0
    for words in pieces:
        segment = []
        for word in words:
            segment.append({"word": word, "start": start, "end": start + 0.3, "speaker": "spk0"})
            start += 0.3
        result.append({"text": "".join(words), "start": segment[0]["start"], "end": start, "words": segment})
    return result


@pytest.mark.parametrize(("language", "pieces", "expected"), CASES)
def test_resegment(language, pieces, expected):
    result = resegment(texts=_segments(pieces), language=language)

    assert [item["text"] for item in result] == [expected]


@pytest.mark.parametrize(("language", "pieces", "expected"), CASES)
def test_resegment_for_spk(language, pieces, expected, tmp_path):
    words = []
    for segment in _segments(pieces):
        segment["words"][-1]["word"] += "▁"  # as saved in words_timestamp.json
        words.extend(segment["words"])
    subtitle = tmp_path / "source.srt"

    resegment_for_spk(all_words=words, language=language, subtitle_file=str(subtitle))

    assert subtitle.read_text(encoding="utf-8").split("\n", 2)[2] == expected


# The segment without word timestamps is taken as one word, with no space of its own
def test_segment_without_words_is_not_glued_to_the_previous_one():
    segments = _segments([[" I", " think", " so."]])
    segments.append({"text": "Yeah.", "start": 0.9, "end": 1.2, "words": []})

    result = resegment(texts=segments, language="en")

    assert [item["text"] for item in result] == ["I think so. Yeah."]


@pytest.mark.parametrize(
    ("language", "pieces", "expected"),
    [
        ("en", [[" I", " think", " so."], [" Yeah."]], "I think so. Yeah"),
        ("zh", [["我", "想", "是。"]], "我想是"),
    ],
)
def test_remove_trailing_punctuation_applies_to_resegmented_cues(language, pieces, expected, monkeypatch):
    monkeypatch.setitem(settings, "del_end_punc", True)
    cues = resegment(texts=_segments(pieces), language=language)

    result = BaseRecogn(detect_language=language)._post_fix(cues)

    assert [item["text"] for item in result] == [expected]


# A cue with no length is appended to the one before it: only the end of the result is trailing
@pytest.mark.parametrize(
    ("language", "first", "second", "expected"),
    [
        ("en", "I think so.", "Bye.", "I think so. Bye"),
        ("zh", "好的。", "再见。", "好的。再见"),
    ],
)
def test_punctuation_between_merged_cues_is_kept(language, first, second, expected, monkeypatch):
    monkeypatch.setitem(settings, "del_end_punc", True)
    segments = [
        {"text": first, "start": 0, "end": 4, "words": [{"word": first, "start": 0, "end": 4}]},
        {"text": second, "start": 7, "end": 7, "words": [{"word": second, "start": 7, "end": 7}]},
    ]
    cues = resegment(texts=segments, language=language)

    result = BaseRecogn(detect_language=language)._post_fix(cues)

    assert [item["text"] for item in result] == [expected]


def _cue(text, start, end):
    return {"text": text, "start_time": start, "end_time": end}


# Other recognisers may hand over text that ends in a space: appending must not make two
@pytest.mark.parametrize(
    ("language", "first", "second", "expected"),
    [
        ("en", "I think so. ", "Bye.", "I think so. Bye"),
        ("zh", "好的。 ", "再见。", "好的。再见"),
    ],
)
def test_no_extra_space_before_an_appended_cue(language, first, second, expected, monkeypatch):
    monkeypatch.setitem(settings, "del_end_punc", True)
    cues = [_cue(first, 0, 4000), _cue(second, 7000, 7000)]

    result = BaseRecogn(detect_language=language)._post_fix(cues)

    assert [item["text"] for item in result] == [expected]


# A cue of punctuation only is dropped before anything is removed from it, so none is left empty
@pytest.mark.parametrize("mark", ["...", "。", "?!"])
def test_punctuation_only_cues_are_dropped(mark, monkeypatch):
    monkeypatch.setitem(settings, "del_end_punc", True)
    cues = [
        _cue(mark, 0, 0),
        _cue("Hello.", 1000, 2000),
        _cue(mark, 2000, 3000),
        _cue(mark, 3000, 3000),
        _cue("World.", 4000, 5000),
    ]

    result = BaseRecogn(detect_language="en")._post_fix(cues)

    assert [item["text"] for item in result] == ["Hello", "World"]
