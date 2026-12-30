import runpy
from pathlib import Path

import pytest


cn_tn = runpy.run_path(str(Path(__file__).resolve().parents[1] / "videotrans/util/cn_tn.py"))


@pytest.mark.parametrize(
    "text, expected",
    [
        ("-5度", "负五度"),
        ("气温-5度", "气温负五度"),
        ("气温－5度", "气温负五度"),
        ("增长率：-3.5%", "增长率 负百分之三点五"),
        ("大约 −12 米", "大约 负十二 米"),
    ],
)
def test_keep_the_minus_sign_of_negative_numbers(text, expected):
    assert cn_tn["TextNorm"](to_banjiao=True)(text) == expected


@pytest.mark.parametrize("text", ["3月-5月", "5-10个", "5%-10%", "COVID-19"])
def test_hyphen_in_a_range_or_name_is_not_read_as_minus(text):
    assert "负" not in cn_tn["TextNorm"](to_banjiao=True)(text)
