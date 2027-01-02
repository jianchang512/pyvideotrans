# -*- coding: utf-8 -*-
"""Tests that the translator/__init__.py split preserves all public imports and behaviour."""


import pytest


class TestTranslatorSplitImports:
    """Verify every commonly-imported name is reachable from videotrans.translator."""

    def test_run_importable(self):
        from videotrans.translator import run
        assert callable(run)

    def test_get_code_importable(self):
        from videotrans.translator import get_code
        assert callable(get_code)

    def test_get_source_target_code_importable(self):
        from videotrans.translator import get_source_target_code
        assert callable(get_source_target_code)

    def test_get_language_qwen_importable(self):
        from videotrans.translator import get_language_qwen
        assert callable(get_language_qwen)

    def test_is_allow_translate_importable(self):
        from videotrans.translator import is_allow_translate
        assert callable(is_allow_translate)

    def test_get_audio_code_importable(self):
        from videotrans.translator import get_audio_code
        assert callable(get_audio_code)

    def test_get_subtitle_code_importable(self):
        from videotrans.translator import get_subtitle_code
        assert callable(get_subtitle_code)

    def test_get_mkv_code_importable(self):
        from videotrans.translator import get_mkv_code
        assert callable(get_mkv_code)

    def test_check_google_importable(self):
        from videotrans.translator import _check_google
        assert callable(_check_google)

    def test_lang_code_importable(self):
        from videotrans.translator import LANG_CODE
        assert isinstance(LANG_CODE, dict)
        assert 'en' in LANG_CODE
        assert 'zh-cn' in LANG_CODE

    def test_langname_dict_importable(self):
        from videotrans.translator import LANGNAME_DICT
        assert isinstance(LANGNAME_DICT, dict)

    def test_langname_dict_rev_importable(self):
        from videotrans.translator import LANGNAME_DICT_REV
        assert isinstance(LANGNAME_DICT_REV, dict)

    def test_id_name_dict_importable(self):
        from videotrans.translator import _ID_NAME_DICT
        assert isinstance(_ID_NAME_DICT, dict)
        assert len(_ID_NAME_DICT) == 24

    def test_translaste_name_list_importable(self):
        from videotrans.translator import TRANSLASTE_NAME_LIST
        assert isinstance(TRANSLASTE_NAME_LIST, list)
        assert len(TRANSLASTE_NAME_LIST) == 24

    def test_ai_trans_channels_importable(self):
        from videotrans.translator import AI_TRANS_CHANNELS
        assert isinstance(AI_TRANS_CHANNELS, list)
        assert len(AI_TRANS_CHANNELS) == 14

    def test_base_trans_importable(self):
        from videotrans.translator import BaseTrans
        assert BaseTrans is not None


class TestTranslatorIndexConstants:
    """Verify all index constants exist and have correct values."""

    def test_google_index(self):
        from videotrans.translator import GOOGLE_INDEX
        assert GOOGLE_INDEX == 0

    def test_microsoft_index(self):
        from videotrans.translator import MICROSOFT_INDEX
        assert MICROSOFT_INDEX == 1

    def test_m2m100_index(self):
        from videotrans.translator import M2M100_INDEX
        assert M2M100_INDEX == 2

    def test_chatgpt_index(self):
        from videotrans.translator import CHATGPT_INDEX
        assert CHATGPT_INDEX == 3

    def test_deepseek_index(self):
        from videotrans.translator import DEEPSEEK_INDEX
        assert DEEPSEEK_INDEX == 4

    def test_gemini_index(self):
        from videotrans.translator import GEMINI_INDEX
        assert GEMINI_INDEX == 5

    def test_zhipuai_index(self):
        from videotrans.translator import ZHIPUAI_INDEX
        assert ZHIPUAI_INDEX == 6

    def test_azuregpt_index(self):
        from videotrans.translator import AZUREGPT_INDEX
        assert AZUREGPT_INDEX == 7

    def test_locallm_index(self):
        from videotrans.translator import LOCALLLM_INDEX
        assert LOCALLLM_INDEX == 8

    def test_openrouter_index(self):
        from videotrans.translator import OPENROUTER_INDEX
        assert OPENROUTER_INDEX == 9

    def test_litellm_index(self):
        from videotrans.translator import LITELLM_INDEX, AI_TRANS_CHANNELS
        assert LITELLM_INDEX == 25
        assert LITELLM_INDEX in AI_TRANS_CHANNELS

    def test_api_route_index(self):
        from videotrans.translator import API_ROUTE_INDEX, AI_TRANS_CHANNELS
        assert API_ROUTE_INDEX == 26
        assert API_ROUTE_INDEX in AI_TRANS_CHANNELS

    def test_cheaperinference_index(self):
        from videotrans.translator import CHEAPERINFERENCE_INDEX, AI_TRANS_CHANNELS
        assert CHEAPERINFERENCE_INDEX == 27
        assert CHEAPERINFERENCE_INDEX in AI_TRANS_CHANNELS

    def test_atlascloud_index(self):
        from videotrans.translator import ATLASCLOUD_INDEX, AI_TRANS_CHANNELS
        assert ATLASCLOUD_INDEX == 29
        assert ATLASCLOUD_INDEX in AI_TRANS_CHANNELS

    def test_opper_index(self):
        from videotrans.translator import OPPER_INDEX, AI_TRANS_CHANNELS
        assert OPPER_INDEX == 30
        assert OPPER_INDEX in AI_TRANS_CHANNELS

    def test_runcrate_index(self):
        from videotrans.translator import RUNCRATE_INDEX, AI_TRANS_CHANNELS
        assert RUNCRATE_INDEX == 31
        assert RUNCRATE_INDEX in AI_TRANS_CHANNELS

    def test_cloudgpu_index(self):
        from videotrans.translator import CLOUDGPU_INDEX, AI_TRANS_CHANNELS
        assert CLOUDGPU_INDEX == 32
        assert CLOUDGPU_INDEX in AI_TRANS_CHANNELS

    def test_standardcompute_index(self):
        from videotrans.translator import STANDARDCOMPUTE_INDEX, AI_TRANS_CHANNELS
        assert STANDARDCOMPUTE_INDEX == 34
        assert STANDARDCOMPUTE_INDEX in AI_TRANS_CHANNELS

    def test_uberllm_index(self):
        from videotrans.translator import UBERLLM_INDEX, AI_TRANS_CHANNELS
        assert UBERLLM_INDEX == 35
        assert UBERLLM_INDEX in AI_TRANS_CHANNELS

    def test_requesty_index(self):
        from videotrans.translator import REQUESTY_INDEX, AI_TRANS_CHANNELS
        assert REQUESTY_INDEX == 36
        assert REQUESTY_INDEX in AI_TRANS_CHANNELS

    def test_trustedrouter_index(self):
        from videotrans.translator import TRUSTEDROUTER_INDEX, AI_TRANS_CHANNELS
        assert TRUSTEDROUTER_INDEX == 37
        assert TRUSTEDROUTER_INDEX in AI_TRANS_CHANNELS

    def test_openllm_index(self):
        from videotrans.translator import OPENLLM_INDEX, AI_TRANS_CHANNELS
        assert OPENLLM_INDEX == 38
        assert OPENLLM_INDEX in AI_TRANS_CHANNELS

    def test_aigrow_index(self):
        from videotrans.translator import AIGROW_INDEX, AI_TRANS_CHANNELS
        assert AIGROW_INDEX == 39
        assert AIGROW_INDEX in AI_TRANS_CHANNELS

    def test_teamorouter_index(self):
        from videotrans.translator import TEAMOROUTER_INDEX, AI_TRANS_CHANNELS, ID_NAME_DICT
        assert TEAMOROUTER_INDEX == 40
        assert TEAMOROUTER_INDEX in AI_TRANS_CHANNELS
        assert ID_NAME_DICT[TEAMOROUTER_INDEX].key_name == "teamorouter_key"
    
    def test_onomeo_index(self):
        from videotrans.translator import ONOMEO_INDEX, AI_TRANS_CHANNELS
        assert ONOMEO_INDEX == 41
        assert ONOMEO_INDEX in AI_TRANS_CHANNELS


    def test_atmorouter_index(self):
        from videotrans.translator import ATMOROUTER_INDEX, AI_TRANS_CHANNELS, ID_NAME_DICT
        assert ATMOROUTER_INDEX == 44
        assert ATMOROUTER_INDEX in AI_TRANS_CHANNELS
        assert ID_NAME_DICT[ATMOROUTER_INDEX].key_name == "atmorouter_key"

    def test_llmtr_index(self):
        from videotrans.translator import LLMTR_INDEX, AI_TRANS_CHANNELS, ID_NAME_DICT
        assert LLMTR_INDEX == 42
        assert LLMTR_INDEX in AI_TRANS_CHANNELS
        assert ID_NAME_DICT[LLMTR_INDEX].key_name == "llmtr_key"
    def test_straitly_index(self):
        from videotrans.translator import STRAITLY_INDEX, AI_TRANS_CHANNELS, ID_NAME_DICT
        assert STRAITLY_INDEX == 43
        assert STRAITLY_INDEX in AI_TRANS_CHANNELS
        assert ID_NAME_DICT[STRAITLY_INDEX].key_name == "straitly_key"
        assert ID_NAME_DICT[STRAITLY_INDEX].win == "straitly"
        assert ID_NAME_DICT[STRAITLY_INDEX].imp == "._straitly"

    def test_morse_index(self):
        from videotrans.translator import MORSE_INDEX, AI_TRANS_CHANNELS, ID_NAME_DICT
        assert MORSE_INDEX == 45
        assert MORSE_INDEX in AI_TRANS_CHANNELS
        assert ID_NAME_DICT[MORSE_INDEX].key_name == "morse_key"
        assert ID_NAME_DICT[MORSE_INDEX].win == "morse"
        assert ID_NAME_DICT[MORSE_INDEX].imp == "._morse"

    def test_opendesigngo_index(self):
        from videotrans.translator import OPENDESIGNGO_INDEX, AI_TRANS_CHANNELS, ID_NAME_DICT
        assert OPENDESIGNGO_INDEX == 46
        assert OPENDESIGNGO_INDEX in AI_TRANS_CHANNELS
        assert ID_NAME_DICT[OPENDESIGNGO_INDEX].name == "OpenDesign Go"
        assert ID_NAME_DICT[OPENDESIGNGO_INDEX].key_name == "opendesigngo_key"
        assert ID_NAME_DICT[OPENDESIGNGO_INDEX].win == "opendesigngo"
        assert ID_NAME_DICT[OPENDESIGNGO_INDEX].imp == "._opendesigngo"

    def test_impactrelay_index(self):
        from videotrans.translator import IMPACTRELAY_INDEX, AI_TRANS_CHANNELS, ID_NAME_DICT
        assert IMPACTRELAY_INDEX == 47
        assert IMPACTRELAY_INDEX in AI_TRANS_CHANNELS
        assert ID_NAME_DICT[IMPACTRELAY_INDEX].name == "Impact Relay"
        assert ID_NAME_DICT[IMPACTRELAY_INDEX].key_name == "impactrelay_key"
        assert ID_NAME_DICT[IMPACTRELAY_INDEX].win == "impactrelay"
        assert ID_NAME_DICT[IMPACTRELAY_INDEX].imp == "._impactrelay"

    def test_topxai_index(self):
        from videotrans.translator import TOPXAI_INDEX, AI_TRANS_CHANNELS, ID_NAME_DICT
        assert TOPXAI_INDEX == 54
        assert TOPXAI_INDEX in AI_TRANS_CHANNELS
        assert ID_NAME_DICT[TOPXAI_INDEX].name == "TopxAI"
        assert ID_NAME_DICT[TOPXAI_INDEX].key_name == "topxai_key"
        assert ID_NAME_DICT[TOPXAI_INDEX].win == "topxai"
        assert ID_NAME_DICT[TOPXAI_INDEX].imp == "._topxai"

        

    def test_infer_index(self):
        from videotrans.translator import INFER_INDEX, AI_TRANS_CHANNELS, ID_NAME_DICT
        assert INFER_INDEX == 52
        assert INFER_INDEX in AI_TRANS_CHANNELS
        assert ID_NAME_DICT[INFER_INDEX].name == "Infer"
        assert ID_NAME_DICT[INFER_INDEX].key_name == "infer_key"
        assert ID_NAME_DICT[INFER_INDEX].win == "infer"
        assert ID_NAME_DICT[INFER_INDEX].imp == "._infer"

    def test_hopscotch_index(self):
        from videotrans.translator import HOPSCOTCH_INDEX, AI_TRANS_CHANNELS, ID_NAME_DICT
        assert HOPSCOTCH_INDEX == 51
        assert HOPSCOTCH_INDEX in AI_TRANS_CHANNELS
        assert ID_NAME_DICT[HOPSCOTCH_INDEX].key_name == "hopscotch_key"

    def test_dory2metal_index(self):
        from videotrans.translator import DORY2METAL_INDEX, AI_TRANS_CHANNELS, ID_NAME_DICT
        assert DORY2METAL_INDEX == 55
        assert DORY2METAL_INDEX in AI_TRANS_CHANNELS
        assert ID_NAME_DICT[DORY2METAL_INDEX].key_name == "dory2metal_api"


    def test_ruapi_index(self):
        from videotrans.translator import RUAPI_INDEX, AI_TRANS_CHANNELS, ID_NAME_DICT
        assert RUAPI_INDEX == 50
        assert RUAPI_INDEX in AI_TRANS_CHANNELS
        assert ID_NAME_DICT[RUAPI_INDEX].name == "RuAPI"
        assert ID_NAME_DICT[RUAPI_INDEX].key_name == "ruapi_key"
        assert ID_NAME_DICT[RUAPI_INDEX].win == "ruapi"
        assert ID_NAME_DICT[RUAPI_INDEX].imp == "._ruapi"


    def test_airub_index(self):
        from videotrans.translator import AIRUB_INDEX, AI_TRANS_CHANNELS, ID_NAME_DICT
        assert AIRUB_INDEX == 49
        assert AIRUB_INDEX in AI_TRANS_CHANNELS
        assert ID_NAME_DICT[AIRUB_INDEX].name == "airub"
        assert ID_NAME_DICT[AIRUB_INDEX].key_name == "airub_key"
        assert ID_NAME_DICT[AIRUB_INDEX].win == "airub"
        assert ID_NAME_DICT[AIRUB_INDEX].imp == "._airub"

    def test_atlara_index(self):
        from videotrans.translator import ATLARA_INDEX, AI_TRANS_CHANNELS, ID_NAME_DICT
        assert ATLARA_INDEX == 48
        assert ATLARA_INDEX in AI_TRANS_CHANNELS
        assert ID_NAME_DICT[ATLARA_INDEX].name == "Atlara"
        assert ID_NAME_DICT[ATLARA_INDEX].key_name == "atlara_key"
        assert ID_NAME_DICT[ATLARA_INDEX].win == "atlara"
        assert ID_NAME_DICT[ATLARA_INDEX].imp == "._atlara"

                
    def test_infistar_index(self):
        from videotrans.translator import INFISTAR_INDEX, AI_TRANS_CHANNELS
        assert INFISTAR_INDEX == 28
        assert INFISTAR_INDEX in AI_TRANS_CHANNELS

    def test_siliconflow_index(self):
        from videotrans.translator import SILICONFLOW_INDEX
        assert SILICONFLOW_INDEX == 10

    def test_ai302_index(self):
        from videotrans.translator import AI302_INDEX
        assert AI302_INDEX == 11

    def test_qwenmt_index(self):
        from videotrans.translator import QWENMT_INDEX
        assert QWENMT_INDEX == 12

    def test_zijie_index(self):
        from videotrans.translator import ZIJIE_INDEX
        assert ZIJIE_INDEX == 13

    def test_tencent_index(self):
        from videotrans.translator import TENCENT_INDEX
        assert TENCENT_INDEX == 14

    def test_baidu_index(self):
        from videotrans.translator import BAIDU_INDEX
        assert BAIDU_INDEX == 15

    def test_deepl_index(self):
        from videotrans.translator import DEEPL_INDEX
        assert DEEPL_INDEX == 16

    def test_deeplx_index(self):
        from videotrans.translator import DEEPLX_INDEX
        assert DEEPLX_INDEX == 17

    def test_ali_index(self):
        from videotrans.translator import ALI_INDEX
        assert ALI_INDEX == 18

    def test_libre_index(self):
        from videotrans.translator import LIBRE_INDEX
        assert LIBRE_INDEX == 19

    def test_minimax_index(self):
        from videotrans.translator import MINIMAX_INDEX
        assert MINIMAX_INDEX == 20

    def test_xiaomi_index(self):
        from videotrans.translator import XIAOMI_INDEX
        assert XIAOMI_INDEX == 21

    def test_camb_index(self):
        from videotrans.translator import CAMB_INDEX
        assert CAMB_INDEX == 22

    def test_transapi_index(self):
        from videotrans.translator import TRANSAPI_INDEX
        assert TRANSAPI_INDEX == 23


class TestTranslatorGetCode:
    """Verify get_code() function works correctly."""

    def test_none_returns_none(self):
        from videotrans.translator import get_code
        assert get_code(None) is None

    def test_dash_returns_none(self):
        from videotrans.translator import get_code
        assert get_code('-') is None

    def test_no_returns_none(self):
        from videotrans.translator import get_code
        assert get_code('No') is None

    def test_empty_string_returns_none(self):
        from videotrans.translator import get_code
        assert get_code('') is None

    def test_zh_maps_to_zh_cn(self):
        from videotrans.translator import get_code
        assert get_code('zh') == 'zh-cn'

    def test_lang_code_passthrough(self):
        from videotrans.translator import get_code
        assert get_code('en') == 'en'
        assert get_code('fr') == 'fr'
        assert get_code('ja') == 'ja'

    def test_display_name_returns_code(self):
        from videotrans.translator import get_code
        from videotrans.translator import LANGNAME_DICT_REV
        for display_name, code in list(LANGNAME_DICT_REV.items())[:5]:
            result = get_code(display_name)
            assert result == code, f"get_code({display_name!r}) = {result!r}, expected {code!r}"


class TestTranslatorGetSourceTargetCode:
    """Verify get_source_target_code() function works correctly."""

    def test_no_source_no_target(self):
        from videotrans.translator import get_source_target_code
        result = get_source_target_code(show_source=None, show_target=None)
        assert result == (None, None)

    def test_google_channel(self):
        from videotrans.translator import get_source_target_code, GOOGLE_INDEX
        src, tgt = get_source_target_code(
            show_source='en', show_target='zh-cn', translate_type=GOOGLE_INDEX
        )
        assert src == 'en'
        assert tgt == 'zh-cn'

    def test_ai_channel(self):
        from videotrans.translator import get_source_target_code, CHATGPT_INDEX
        src, tgt = get_source_target_code(
            show_source='en', show_target='zh-cn', translate_type=CHATGPT_INDEX
        )
        assert src == 'English'
        assert tgt == 'Simplified Chinese'

    def test_baidu_channel(self):
        from videotrans.translator import get_source_target_code, BAIDU_INDEX
        src, tgt = get_source_target_code(
            show_source='en', show_target='zh-cn', translate_type=BAIDU_INDEX
        )
        assert src == 'en'
        assert tgt == 'zh'

    def test_unknown_language_passthrough(self):
        from videotrans.translator import get_source_target_code
        src, tgt = get_source_target_code(
            show_source='xyz', show_target='abc', translate_type=0
        )
        assert src == 'xyz'
        assert tgt == 'abc'

    def test_dash_source_skipped(self):
        from videotrans.translator import get_source_target_code, GOOGLE_INDEX
        src, tgt = get_source_target_code(
            show_source='-', show_target='zh-cn', translate_type=GOOGLE_INDEX
        )
        assert src == '-'
        assert tgt == 'zh-cn'


class TestTranslatorIsAllowTranslate:
    """Verify is_allow_translate() function works correctly."""

    def test_google_always_allowed(self):
        from videotrans.translator import is_allow_translate, GOOGLE_INDEX
        assert is_allow_translate(translate_type=GOOGLE_INDEX) is True

    def test_microsoft_always_allowed(self):
        from videotrans.translator import is_allow_translate, MICROSOFT_INDEX
        assert is_allow_translate(translate_type=MICROSOFT_INDEX) is True

    def test_only_key_true(self):
        from videotrans.translator import is_allow_translate, GOOGLE_INDEX
        assert is_allow_translate(translate_type=GOOGLE_INDEX, only_key=True) is True


class TestTranslatorAudioCode:
    """Verify get_audio_code() function works correctly."""

    def test_auto_for_none(self):
        from videotrans.translator import get_audio_code
        assert get_audio_code(show_source=None) == 'auto'

    def test_auto_for_dash(self):
        from videotrans.translator import get_audio_code
        assert get_audio_code(show_source='-') == 'auto'

    def test_auto_for_auto(self):
        from videotrans.translator import get_audio_code
        assert get_audio_code(show_source='auto') == 'auto'

    def test_english_code(self):
        from videotrans.translator import get_audio_code
        assert get_audio_code(show_source='en') == 'en'

    def test_zh_cn_code(self):
        from videotrans.translator import get_audio_code
        assert get_audio_code(show_source='zh-cn') == 'zh-cn'


class TestTranslatorSubtitleCode:
    """Verify get_subtitle_code() function works correctly."""

    def test_english(self):
        from videotrans.translator import get_subtitle_code
        assert get_subtitle_code(show_target='en') == 'eng'

    def test_zh_cn(self):
        from videotrans.translator import get_subtitle_code
        assert get_subtitle_code(show_target='zh-cn') == 'zho'

    def test_fallback_to_eng(self):
        from videotrans.translator import get_subtitle_code
        assert get_subtitle_code(show_target='nonexistent') == 'eng'


class TestTranslatorMkvCode:
    """Verify get_mkv_code() function works correctly."""

    def test_fra_to_fre(self):
        from videotrans.translator import get_mkv_code
        assert get_mkv_code('fra') == 'fre'

    def test_deu_to_ger(self):
        from videotrans.translator import get_mkv_code
        assert get_mkv_code('deu') == 'ger'

    def test_zho_to_chi(self):
        from videotrans.translator import get_mkv_code
        assert get_mkv_code('zho') == 'chi'

    def test_ces_to_cze(self):
        from videotrans.translator import get_mkv_code
        assert get_mkv_code('ces') == 'cze'

    def test_ell_to_gre(self):
        from videotrans.translator import get_mkv_code
        assert get_mkv_code('ell') == 'gre'

    def test_fas_to_per(self):
        from videotrans.translator import get_mkv_code
        assert get_mkv_code('fas') == 'per'

    def test_msa_to_may(self):
        from videotrans.translator import get_mkv_code
        assert get_mkv_code('msa') == 'may'

    def test_nld_to_dut(self):
        from videotrans.translator import get_mkv_code
        assert get_mkv_code('nld') == 'dut'

    def test_ron_to_rum(self):
        from videotrans.translator import get_mkv_code
        assert get_mkv_code('ron') == 'rum'

    def test_unknown_code_passthrough(self):
        from videotrans.translator import get_mkv_code
        assert get_mkv_code('eng') == 'eng'
        assert get_mkv_code('jpn') == 'jpn'


class TestTranslatorRunCallable:
    """Verify run() is callable and has correct signature."""

    def test_run_is_callable(self):
        from videotrans.translator import run
        import inspect
        assert callable(run)
        sig = inspect.signature(run)
        params = list(sig.parameters.keys())
        assert 'translate_type' in params
        assert 'text_list' in params
        assert 'is_test' in params
        assert 'source_code' in params
        assert 'target_code' in params
        assert 'uuid' in params


class TestOpenAICompatAnswer:
    """The model's answer may carry both tags, one of them or none."""

    @pytest.mark.parametrize("answer", [
        "<TRANSLATED_TEXT>Hallo</TRANSLATED_TEXT>",
        "Hallo</TRANSLATED_TEXT>",
        "<TRANSLATED_TEXT>\nHallo",
        "Hallo",
    ])
    def test_tags_are_removed(self, answer):
        from types import SimpleNamespace as NS
        from videotrans.translator._dory2metal import Dory2Metal
        channel = Dory2Metal(text_list=[], target_code="de", is_test=True)
        channel._get_prompt = lambda *a: "prompt"
        channel._create_completion = lambda kwargs: NS(choices=[NS(message=NS(content=answer))])
        assert channel._item_task("Hello") == "Hallo"
