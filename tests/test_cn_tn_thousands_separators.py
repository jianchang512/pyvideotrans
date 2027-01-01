import runpy
from pathlib import Path

import pytest


cn_tn = runpy.run_path(str(Path(__file__).resolve().parents[1] / "videotrans/util/cn_tn.py"))


@pytest.mark.parametrize(
    "text, expected",
    [
        ("价格是1,000元", "价格是一千元"),
        ("房价10,000,000元", "房价一千万元"),
        ("营收3,500.5万元", "营收三千五百点五万元"),
        ("１,０００元", "一千元"),
        ("一共1,234,567人", "一共一百二十三万四千五百六十七人"),
        ("共有2,300多个", "共有两千三百多个"),
        ("总共1,000，然后", "总共一千,然后"),
        ("增长1,000%", "增长百分之一千"),
        ("亏损：-1,005元", "亏损 负一千零五元"),
    ],
)
def test_read_a_number_with_thousands_separators_as_one_number(text, expected):
    assert cn_tn["TextNorm"](to_banjiao=True)(text) == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("第1,2,3名", "第一,二,三名"),
        ("2024,2025", "二零二四,二零二五"),
        ("选100，200或300", "选一百,两百或三百"),
        ("编号1534，200个", "编号一五三四,两百个"),
    ],
)
def test_commas_between_separate_numbers_are_kept(text, expected):
    assert cn_tn["TextNorm"](to_banjiao=True)(text) == expected
