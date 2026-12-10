import pytest

from videotrans import tts
from videotrans.configure._default_params import channel_default_params
from videotrans.util.help_role import role_menu


def test_lokutor_channel():
    assert tts.LOKUTOR_TTS == 42
    provider = tts.ID_NAME_DICT[tts.LOKUTOR_TTS]
    assert provider.name == "Lokutor"
    assert provider.key_name == "lokutor_key"
    assert provider.win == "lokutor"
    assert provider.imp == "._lokutor"
    assert channel_default_params("lokutor") == {"lokutor_key": ""}


def test_lokutor_voices_are_the_same_for_every_language():
    voices = ["No", "F1", "F2", "F3", "F4", "F5", "M1", "M2", "M3", "M4", "M5"]
    assert role_menu(tts.LOKUTOR_TTS) == voices
    assert role_menu(tts.LOKUTOR_TTS, "es") == voices


@pytest.mark.parametrize("code", ["en", "es", "es-419", "ca", "gl", "pt", "pt-br", "fr", "it", "de", "nl", "pl", "ro", "ru"])
def test_lokutor_speaks_its_languages(code):
    assert tts.is_allow_lang(langcode=code, tts_type=tts.LOKUTOR_TTS) is True


@pytest.mark.parametrize("code", ["zh-cn", "ja", "ko", "ar", "vi"])
def test_lokutor_flags_other_languages(code):
    assert tts.is_allow_lang(langcode=code, tts_type=tts.LOKUTOR_TTS) is not True
