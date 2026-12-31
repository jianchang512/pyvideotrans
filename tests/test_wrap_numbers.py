import pytest

from videotrans.util.help_srt import simple_wrap


@pytest.mark.parametrize(
    ("text", "number"),
    [
        ("这台笔记本电脑的价格大约是1,299.99美元左右吧", "1,299.99"),
        ("今年公司的总收入增长到了12.5亿元人民币左右", "12.5"),
        ("这座城市现在的常住人口大约有1250000人左右", "1250000"),
    ],
)
def test_number_stays_on_one_line(text, number):
    lines = simple_wrap(text, 15, "zh-cn").split("\n")

    assert len(lines) > 1
    assert any(number in line for line in lines)
    assert "".join(lines) == text


@pytest.mark.parametrize("start", range(1, 30))
@pytest.mark.parametrize("number", ["3.5", "1,299.99", "1,250,000"])
def test_number_is_kept_at_every_position(start, number):
    text = "字" * start + number + "字" * 20

    lines = simple_wrap(text, 15, "zh-cn").split("\n")

    assert any(number in line for line in lines)
    assert "".join(lines) == text
    # the last line may take a short rest of up to a third of a line
    assert all(len(line) <= 20 for line in lines)


def test_number_longer_than_a_line_is_not_lost():
    text = "1234567890" * 4 + "是一个很长的数字"

    assert simple_wrap(text, 15, "zh-cn").replace("\n", "") == text


def test_punctuation_after_a_number_still_breaks_the_line():
    text = "这家公司是在2024年成立的共有35,后来人数越来越多了"

    assert simple_wrap(text, 18, "zh-cn").split("\n")[0].endswith("35,")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(
            "请所有的同事务必在今天中午12:30在公司会议室集合",
            "请所有的同事务必在今天中午\n12:30在公司会议室集合",
            id="break-before-colon",
        ),
        pytest.param(
            "请所有同事务必在今天中午12:30在公司会议室集合",
            "请所有同事务必在今天中午\n12:30在公司会议室集合",
            id="break-after-colon",
        ),
        pytest.param(
            "字" * 12 + "12:30:45" + "字" * 9,
            "字" * 12 + "\n12:30:45" + "字" * 9,
            id="hours-minutes-seconds",
        ),
        pytest.param("中午12:30集合", "中午12:30集合", id="fits"),
        pytest.param(
            "字" * 12 + "时间:30分钟后在公司会议室集合",
            "字" * 12 + "时间:\n30分钟后在公司会议室集合",
            id="colon-after-word",
        ),
        pytest.param(
            "字" * 13 + "3：2" + "字" * 10,
            "字" * 13 + "3：\n2" + "字" * 10,
            id="fullwidth-colon",
        ),
        pytest.param(
            "字" * 12 + "12:,30" + "字" * 9,
            "字" * 12 + "12:,\n30" + "字" * 9,
            id="colon-before-punctuation",
        ),
    ],
)
def test_wrap_with_colon(text, expected):
    assert simple_wrap(text, language="zh-cn") == expected
