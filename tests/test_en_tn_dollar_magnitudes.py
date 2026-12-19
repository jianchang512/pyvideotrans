import pytest

from videotrans.util.en_tn import EnglishNormalizer


@pytest.mark.parametrize(
    "text, expected",
    [
        ("$5 million", "five million dollars"),
        ("$5m", "five million dollars"),
        ("$2.5bn", "two point five billion dollars"),
        ("$3 billion", "three billion dollars"),
        ("$1.5k", "one point five thousand dollars"),
        ("$5 thousand", "five thousand dollars"),
        ("$5 Million", "five million dollars"),
        ("$5 million.", "five million dollars."),
        ("$5bn,", "five billion dollars,"),
        ("$5", "five dollars"),
        ("$1.25", "one dollar, twenty-five cents"),
        ("$1,000", "one thousand dollars"),
        ("$5 minutes", "five dollars minutes"),
        ("$5 more", "five dollars more"),
        ("$5 mmm", "five dollars mmm"),
        ("$0.99", "ninety-nine cents"),
        ("$1.999.", "one point nine nine nine dollars."),
        ("$2.5 million...", "two point five million dollars..."),
        ("$5.", "five dollars."),
        ("£2.5bn", "two point five billion pounds"),
    ],
)
def test_dollar_magnitudes_are_spoken_correctly(text, expected):
    assert EnglishNormalizer()(text) == expected


def test_normalize_numbers_expands_dollar_magnitudes_directly():
    normalizer = EnglishNormalizer()

    assert normalizer.normalize_numbers("$2.5bn") == "two point five billion dollars"


def test_normalize_numbers_preserves_trailing_nonbreaking_space():
    normalizer = EnglishNormalizer()

    assert normalizer.normalize_numbers("$5m\u00a0each") == "five million dollars each"


def test_call_preserves_space_after_dollar_magnitude():
    assert EnglishNormalizer()("$5m\u00a0each") == "five million dollars each"
