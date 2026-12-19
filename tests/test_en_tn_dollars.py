import pytest

from videotrans.util.en_tn import EnglishNormalizer


@pytest.mark.parametrize(
    "text, expected",
    [
        ("$5 million", "five million dollars"),
        ("$2.5bn", "two point five billion dollars"),
        ("$20k", "twenty thousand dollars"),
        ("It raised $1.2 billion.", "it raised one point two billion dollars."),
        ("$3 trillion debt", "three trillion dollars debt"),
        ("$5 more", "five dollars more"),
        ("$1.50", "one dollar, fifty cents"),
        ("$1,000.50", "one thousand dollars, fifty cents"),
    ],
)
def test_dollars_are_spoken_correctly(text, expected):
    assert EnglishNormalizer()(text) == expected
