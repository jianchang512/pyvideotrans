import pytest

from videotrans.util.en_tn import EnglishNormalizer

APOSTROPHES = ["\u2018", "\u2019", "\u02bc", "\uff07"]


@pytest.mark.parametrize("char", APOSTROPHES, ids=[f"U+{ord(c):04X}" for c in APOSTROPHES])
@pytest.mark.parametrize(
    "context",
    ["We{a}ll be there.", "don{a}t", "it{a}s", "O{a}Neil", "the 1990{a}s"],
)
def test_joining_apostrophe_reads_like_ascii_apostrophe(char, context):
    normalize = EnglishNormalizer()
    assert normalize(context.format(a=char)) == normalize(context.format(a="'"))


def test_apostrophe_quotes_are_dropped():
    normalize = EnglishNormalizer()
    assert normalize("\u2018hello\u2019") == "hello"
    assert normalize("Say \u2018hello\u2019世界.") == "say hello."
    assert normalize("Welcome to 北京\u2018Beijing\u2019.") == "welcome to beijing."


def test_apostrophe_thousands_separator_is_dropped():
    normalize = EnglishNormalizer()
    assert normalize("1\u2019000 francs") == normalize("1000 francs")
