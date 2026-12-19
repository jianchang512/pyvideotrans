import pytest

from videotrans.configure._languages_dict import LANGUAGE_M2M100
from videotrans.configure.constants import LANG_CODE
from videotrans.translator import (
    LANGNAME_DICT,
    M2M100_INDEX,
    get_source_target_code,
)


def _resolve(source, target):
    return get_source_target_code(
        show_source=source,
        show_target=target,
        translate_type=M2M100_INDEX,
    )


def test_m2m100_resolves_filipino_app_codes():
    assert _resolve("en", "fil") == ("__en__", "__tl__")
    assert _resolve("fil", "en") == ("__tl__", "__en__")


def test_m2m100_resolves_filipino_display_name():
    assert _resolve("en", LANGNAME_DICT["fil"]) == ("__en__", "__tl__")
    assert _resolve(LANGNAME_DICT["fil"], "en") == ("__tl__", "__en__")


@pytest.mark.parametrize("app_code", LANGUAGE_M2M100)
def test_m2m100_app_language_resolution_is_compatible(app_code):
    _, resolved = _resolve("en", app_code)

    if app_code == "zh":
        assert resolved == LANGUAGE_M2M100[app_code]
    elif app_code not in LANG_CODE:
        assert resolved is None
    elif app_code == "fil":
        assert resolved == LANGUAGE_M2M100[app_code]
    else:
        google_prefix = LANG_CODE[app_code][0].split("-")[0]
        assert resolved == LANGUAGE_M2M100.get(google_prefix)


@pytest.mark.parametrize(
    "app_code", (LANGUAGE_M2M100.keys() & LANG_CODE.keys()) | {"zh"}
)
def test_m2m100_accepted_app_language_has_a_model_code(app_code):
    _, resolved = _resolve("en", app_code)

    assert resolved is not None
