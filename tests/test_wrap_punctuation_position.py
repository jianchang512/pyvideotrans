import pytest

from videotrans.util.help_srt import simple_wrap


@pytest.mark.parametrize(
    ("text", "language", "expected"),
    [
        ("妈妈让我去超市买一些新鲜的蔬菜、水果和一盒牛奶回来", "zh-cn",
         "妈妈让我去超市买一些新鲜的蔬菜、\n水果和一盒牛奶回来"),
        ("他笑着对我们说：“明天一定准时到。”然后就挂了电话", "zh-cn",
         "他笑着对我们说：“明天一定准时到。”\n然后就挂了电话"),
        ("老師問大家：「你們聽懂了嗎？」教室裡沒有人回答", "zh-tw",
         "老師問大家：「你們聽懂了嗎？」\n教室裡沒有人回答"),
        ("医生建议我们每天至少喝八杯水（大约两升）来保持健康", "zh-cn",
         "医生建议我们每天至少喝八杯水\n（大约两升）来保持健康"),
    ],
)
def test_punctuation_moves_to_its_own_side_of_the_break(text, language, expected):
    assert simple_wrap(text, 15, language) == expected


@pytest.mark.parametrize("start", range(1, 30))
@pytest.mark.parametrize("mark", ["。", "，", "、", "：", "？", "！", "）", "》", "」", "”", "。”"])
def test_no_line_starts_with_closing_punctuation(start, mark):
    text = "字" * start + mark + "字" * 20

    lines = simple_wrap(text, 15, "zh-cn").split("\n")

    assert not [ln for ln in lines if ln[0] in mark]
    assert "".join(lines) == text


@pytest.mark.parametrize("start", range(1, 30))
@pytest.mark.parametrize("mark", ["（", "《", "「", "“", "“《"])
def test_no_line_ends_with_an_opening_mark(start, mark):
    text = "字" * start + mark + "字" * 20

    lines = simple_wrap(text, 15, "zh-cn").split("\n")

    assert not [ln for ln in lines if ln[-1] in mark]
    assert "".join(lines) == text


def test_quotes_of_other_languages_stay():
    # the apostrophe belongs to the word that follows it
    text = "You really should go and tell ’em that we are leaving tonight"

    assert simple_wrap(text, 35, "en") == "You really should go and tell \n’em that we are leaving tonight"


def test_a_long_run_of_marks_is_still_broken():
    text = "太好了" + "！" * 40

    lines = simple_wrap(text, 15, "zh-cn").split("\n")

    assert max(map(len, lines)) <= 18
    assert "".join(lines) == text
