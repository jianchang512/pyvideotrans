import pytest

from videotrans.util.en_tn import EnglishNormalizer


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Meet me at 7pm.", "meet me at seven pm."),
        ("Open 9am-5pm", "open nine am-five pm"),
        ("A 3D printer", "a three d printer"),
        ("Run 10km in 45min", "run ten km in forty-five min"),
        ("It weighs 2.5kg", "it weighs two point five kg"),
        ("A 1,000m race", "a one thousand m race"),
        ("An MP3 file in 4K", "an mp three file in four k"),
        ("H2O and B12", "h two o and b twelve"),
    ],
)
def test_numbers_are_separated_from_attached_letters(text, expected):
    assert EnglishNormalizer()(text) == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("10 km", "ten km"),
        ("COVID-19", "covid-nineteen"),
        ("two 747s", "two seven hundred forty-sevens"),
        ("The 2nd and 21st", "the second and twenty-first"),
        ("$5k and 5%", "five thousand dollars and five percent"),
    ],
)
def test_other_numbers_keep_their_spacing(text, expected):
    assert EnglishNormalizer()(text) == expected
