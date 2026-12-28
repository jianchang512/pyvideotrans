import pytest

from videotrans.util.help_srt import simple_wrap


@pytest.mark.parametrize(
    ("text", "maxlen", "language"),
    [
        ("I took a walk across the park today. We saw a fox.", 40, "en"),
        ("Nous avons marché dans le parc hier. Il a plu.", 40, "fr"),
        ("오늘은 날씨가 정말 좋아서 공원에 갔다. 끝났다", 21, "ko"),
    ],
)
def test_short_last_line_keeps_the_space(text, maxlen, language):
    assert simple_wrap(text, maxlen, language) == text


def test_no_second_space_is_added():
    # here the line before was broken after the space, so it still has it
    text = "We walked across the park Go now!"

    assert simple_wrap(text, 29, "en") == text


def test_no_space_is_added_to_a_text_without_one():
    text = "今天天气非常好我们一起去公园散步。好的"

    assert simple_wrap(text, 15, "zh-cn") == text


@pytest.mark.parametrize("maxlen", range(10, 60))
def test_words_are_kept_at_every_length(maxlen):
    text = "The train leaves at seven, so be there early. It will not wait. Take a coat, it may rain. Call me."

    lines = simple_wrap(text, maxlen, "en").split("\n")

    assert " ".join(" ".join(lines).split()) == text
