import runpy
from pathlib import Path

import pytest


cn_tn = runpy.run_path(str(Path(__file__).resolve().parents[1] / "videotrans/util/cn_tn.py"))


@pytest.mark.parametrize(
    "text, expected",
    [
        ("海拔1534.50米", "海拔一千五百三十四点五零米"),
        ("误差0.0001", "误差零点零零零一"),
        ("３．１４１５９。", "三点一四一五九。"),
        ("读数1534.1，编号1534", "读数一千五百三十四点一,编号一五三四"),
        ("编号1534，读数1.2345", "编号一五三四,读数一点二三四五"),
    ],
)
def test_read_decimal_as_one_number_without_changing_identifiers(text, expected):
    assert cn_tn["TextNorm"](to_banjiao=True)(text) == expected
