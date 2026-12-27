import pytest

from videotrans.util.en_tn import EnglishNormalizer

DASHES = [
    "\u2010",  # hyphen
    "\u2011",  # non-breaking hyphen
    "\u2012",  # figure dash
    "\u2013",  # en dash
    "\u2014",  # em dash
    "\u2015",  # horizontal bar
    "\ufe58",  # small em dash
    "\ufe63",  # small hyphen-minus
    "\uff0d",  # full-width hyphen-minus
]


def _ids(chars):
    return [f"U+{ord(c):04X}" for c in chars]


# The character sits between two ASCII letters or digits: it joins them like an ASCII hyphen.
JOINED = [
    "We need 10{d}20 volunteers.",
    "pages 5{d}7",
    "1990{d}2000",
    "score 3{d}2",
    "a well{d}known song",
]


@pytest.mark.parametrize("char", DASHES, ids=_ids(DASHES))
@pytest.mark.parametrize("context", JOINED)
def test_joining_dash_reads_like_ascii_hyphen(char, context):
    normalize = EnglishNormalizer()
    assert normalize(context.format(d=char)) == normalize(context.format(d="-"))


@pytest.mark.parametrize("char", DASHES, ids=_ids(DASHES))
@pytest.mark.parametrize(
    "context",
    [
        "{d}1990 was a good year.",
        "{d}10 dollars? {d}No, 20.",
        "from 3 {d} 5 days",
        "He waited {d}5 minutes.",
        "\u201c{d}10 dollars?\u201d",
        '"{d}10 more," he said.',
        "({d}5)",
        "\u2026{d}10 left",
        "\u00ab{d}5 \u00bb",
        "{d}{d}5 minutes",
        "x {d}{d}5",
    ],
)
def test_dash_before_a_number_is_not_read_as_minus(char, context):
    # A dialogue or spaced dash is dropped, as before; it is not a minus sign.
    normalize = EnglishNormalizer()
    result = normalize(context.format(d=char))
    assert "minus" not in result
    assert result == normalize(context.format(d=""))


@pytest.mark.parametrize(
    "text, expected",
    [
        ("We need 10\u201320 volunteers.", "we need ten-twenty volunteers."),
        ("pages 5\u20137", "pages five-seven"),
        ("score 3\u20142", "score three-two"),
        ("It was \u22125 degrees.", "it was minus five degrees."),
    ],
)
def test_numbers_around_a_dash_stay_separate(text, expected):
    assert EnglishNormalizer()(text) == expected
