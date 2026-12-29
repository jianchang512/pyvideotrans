import pytest

from videotrans.util.help_srt import process_text_to_srt_str, srt_str_to_listdict


def _cue_texts(text):
    return [item["text"] for item in srt_str_to_listdict(process_text_to_srt_str(text))]


def test_long_latin_text_splits_at_question_exclamation_and_semicolon_marks():
    text = "A" * 24 + "? " + "B" * 24 + "! " + "C" * 24 + "; " + "D" * 24

    assert _cue_texts(text) == [
        "A" * 24 + "?",
        "B" * 24 + "!",
        "C" * 24 + ";",
        "D" * 24,
    ]


def test_long_cjk_text_splits_at_question_exclamation_and_semicolon_marks():
    text = "甲" * 18 + "？" + "乙" * 18 + "！" + "丙" * 18 + "；" + "丁" * 18

    assert _cue_texts(text) == [
        "甲" * 18 + "？",
        "乙" * 18 + "！",
        "丙" * 18 + "；",
        "丁" * 18,
    ]


@pytest.mark.parametrize("marks", ["?!", "？！"])
def test_consecutive_question_and_exclamation_marks_stay_with_left_cue(marks):
    text = "A" * 30 + marks + "B" * 30

    assert _cue_texts(text) == ["A" * 30 + marks, "B" * 30]


def test_ellipsis_stays_with_left_cue():
    text = "A" * 30 + "..." + "B" * 30

    assert _cue_texts(text) == ["A" * 30 + "...", "B" * 30]


def test_existing_comma_and_period_splits_are_unchanged():
    for punctuation in (",", ".", "，", "。"):
        text = "A" * 30 + punctuation + "B" * 30
        assert _cue_texts(text) == ["A" * 30 + punctuation, "B" * 30]


@pytest.mark.parametrize("number", ["3.14", "1,234.56", "1.234,56", "١,٠٠٠"])
def test_numeric_separators_stay_inside_a_cue(number):
    sentence = f"The total for all twelve months was {number}."
    assert _cue_texts(sentence + " Please confirm.") == [sentence, "Please confirm."]


def test_punctuation_between_separate_numbers_still_splits():
    text = "The first group has 5. 6 people joined group 1, 2 joined group 3;4 left."
    assert _cue_texts(text) == [
        "The first group has 5.",
        "6 people joined group 1,",
        "2 joined group 3;",
        "4 left.",
    ]


def test_short_lines_are_unchanged():
    text = "Short question? Short answer!"

    assert len(text) <= 50
    assert _cue_texts(text) == [text]


def test_srt_input_passes_through_unchanged():
    srt = "1\n00:00:01,000 --> 00:00:03,000\nQuestion? Answer!"

    assert process_text_to_srt_str(srt) == srt
