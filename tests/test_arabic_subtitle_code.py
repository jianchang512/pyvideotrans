from videotrans.configure._languages_dict import LANG_CODE, SUBTITLE_CODE
from videotrans.translator import LANGNAME_DICT, get_mkv_code, get_subtitle_code


def test_arabic_subtitle_code_is_iso_639_2_t():
    subtitle_code = get_subtitle_code(show_target="ar")

    assert subtitle_code == "ara"
    assert get_mkv_code(subtitle_code) == "ara"
    assert LANG_CODE["ar"][1] == SUBTITLE_CODE["ar"]


def test_arabic_display_name_uses_the_same_subtitle_code():
    assert get_subtitle_code(show_target=LANGNAME_DICT["ar"]) == "ara"
