import pytest

from videotrans.util.help_misc import process_openai_api


@pytest.mark.parametrize(
    "url, expected",
    [
        (
            "HTTPS://Example.com/Gateway/V1?token=AbC",
            "HTTPS://Example.com/Gateway/V1?token=AbC",
        ),
        (
            "https://Example.com/CaseSensitive/Path?key=XyZ",
            "https://Example.com/CaseSensitive/Path?key=XyZ",
        ),
        (
            "Example.com/CaseSensitive/Path",
            "http://Example.com/CaseSensitive/Path",
        ),
        (
            "https://Example.com/V1/Chat/Completions",
            "https://Example.com/v1",
        ),
    ],
)
def test_custom_openai_url_keeps_case(url, expected):
    assert process_openai_api(url) == expected
