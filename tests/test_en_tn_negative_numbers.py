import pytest

from videotrans.util.en_tn import EnglishNormalizer


@pytest.mark.parametrize(
    "text, expected",
    [
        ("-5", "minus five"),
        ("−5", "minus five"),
        ("It was −3.5 degrees.", "it was minus three point five degrees."),
        ("x=−2", "x=minus two"),
        ("-3.5", "minus three point five"),
        (
            "The temperature is -3.5 degrees.",
            "the temperature is minus three point five degrees.",
        ),
        ("(-7)", "(minus seven)"),
        ("-1,000", "minus one thousand"),
        ("x=-5", "x=minus five"),
        ('"-5"', "minus five"),
    ],
)
def test_unary_minus_is_spoken(text, expected):
    assert EnglishNormalizer()(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "1-5",
        "1−5",
        "10-20",
        "2026-12-12",
        "COVID-19",
        "well-known",
        "5 - 10",
        "(555)-123-4567",
        "10:-5",
        "a/-5",
    ],
)
def test_non_unary_hyphens_are_not_spoken_as_minus(text):
    output = EnglishNormalizer()(text)

    assert "minus" not in output
    assert "-" in output
