"""
需要配置信息的渠道的默认参数 在此集中管理

"""
from typing import Dict, Any

from videotrans.configure.constants import (
    GEMINI_TTS_MODELS,
    BF16_MODELS,
    ANIWAFFLE_TTS_MODELS,
    XIAOMI_TTS_MODELS, ELEVENLABS_TTS_MODELS,
    MINIMAXI_TTS_MODELS,
    SILICONFLOW_TTS_MODELS, OPENROUTER_TTS_MODELS, OPENAIRECOGNAPI_MODELS,
    MINIMAX_MODELS,
    XIAOMI_MODELS, AI302_MODELS, BAILIAN_MODELS, CHATGPT_MODELS, AZURE_MODELS, LOCALLLM_MODELS,
    ZHIPUAI_MODELS, DEEPSEEK_MODELS, OPENROUTER_MODELS, WORLDROUTER_MODELS, LITELLM_MODELS, APIROUTE_MODELS, CheaperInference_MODELS,
    SILICONFLOW_MODELS, ZIJIEHUOSHAN_MODELS, GEMINI_MODELS, OPENAITTS_TTS_MODELS, INFISTAR_MODELS, ATLASCLOUD_MODELS, OPPER_MODELS, RUNCRATE_MODELS

)

_default = {
    "ai302": {
        # 302.ai
        "ai302_key": "",
        "ai302_model": AI302_MODELS.split(',')[0],
    },
    "api_route": {
        # api-route.com
        "api_route_key": "",
        "api_route_model": APIROUTE_MODELS.split(',')[0],
        "api_route_max_token": 16384,
    },
    "atlascloud": {
        "atlascloud_key": "",
        "atlascloud_model": ATLASCLOUD_MODELS.split(',')[0],
        "atlascloud_max_token": 16384,
    },
    "audiocpp":{
        "audiocpp_model":"omnivoice"#默认使用TTS模型
    },
    "azure": {
        # azure gpt
        "azure_api": "",
        "azure_key": "",
        "azure_model": AZURE_MODELS.split(',')[0],
    },
    "azuretts":{
        "azuretts_key":"",
        "azuretts_region":""
    },
    "bailian": {
        # 千问百炼 API
        "bailian_key": "",
        "bailian_spaceid": "",
        "bailian_domains": "",
        "bailian_model": BAILIAN_MODELS.split(',')[0],
        "bailian_tts_model": "qwen3-tts-flash",
        "bailian_reasoning_effort":"none"
    },
    "bf16": {
        "bf16_key": "",
        "bf16_model": BF16_MODELS.split(',')[0],
    },
    "chatgpt": {
        # openai chatgpt
        "chatgpt_api": "",
        "chatgpt_key": "",
        "chatgpt_reasoning_effort": "none",
        "chatgpt_max_token": 16384,
        "chatgpt_model": CHATGPT_MODELS.split(',')[0],
    },
    "cheaperinference": {
        "cheaperinference_key": "",
        "cheaperinference_model": CheaperInference_MODELS.split(',')[0],
        "cheaperinference_max_token": 16384,
    },
    "deepseek": {
        # deepseek
        "deepseek_key": "",  # SK 密钥
        "deepseek_reasoning_effort":"none",
        "deepseek_model": DEEPSEEK_MODELS.split(',')[0],
        "deepseek_max_token": 16384,  # 最大输出64k
    },
    "fishaudio":{
        "fishaudio_key":"",
        "fishaudio_tts_model":"s3-pro"
    },
    "gemini": {
        # gemini
        "gemini_key": "",
        "gemini_model": GEMINI_MODELS.split(',')[0],
        "gemini_max_token": 16384,
        "gemini_ttsstyle": "",
        "gemini_tts_model": GEMINI_TTS_MODELS.split(',')[0],
        "gemini_reasoning_effort":"default",
    },
    "infistar": {
        "infistar_key": "",
        "infistar_model": INFISTAR_MODELS.split(',')[0],
        "infistar_max_token": 16384,
    },
    "litellm": {
        # liteLLM
        "litellm_api": 'http://localhost:4000/v1',
        "litellm_key": "",
        "litellm_reasoning_effort": "none",
        "litellm_model": LITELLM_MODELS.split(',')[0],
        "litellm_max_token": 16384,
    },
    "localllm": {
        # localLLM
        "localllm_api": "",
        "localllm_key": "",
        "localllm_reasoning_effort": "none",
        "localllm_model": LOCALLLM_MODELS.split(',')[0],
        "localllm_max_token": 8192,
    },
    "minimaxi": {
        # minimax
        "minimaxi_key": "",
        "minimaxi_api": "api.minimax.cn",
        "minimaxi_emotion": "",
        "minimaxi_tts_model": MINIMAXI_TTS_MODELS.split(',')[0],
        "minimaxi_text_model": MINIMAX_MODELS.split(',')[0],
        "minimaxi_max_token": 16384,
        "minimaxi_reasoning_effort":"none",
    },
    "openairecognapi": {
        # openai speech to text
        "openairecognapi_api": "",
        "openairecognapi_key": "",
        "openairecognapi_prompt": "",
        "openairecognapi_model": OPENAIRECOGNAPI_MODELS.split(',')[0],
    },
    "openaitts": {
        # openai tts
        "openaitts_api": "",
        "openaitts_key": "",
        "openaitts_tts_model": OPENAITTS_TTS_MODELS.split(',')[0],
        "openaitts_role": "",
        "openaitts_instructions": "",
    },
    "openrouter": {
        # openrouter.ai
        "openrouter_key": "",
        "openrouter_reasoning_effort": "none",
        "openrouter_model": OPENROUTER_MODELS.split(',')[0],
        "openrouter_tts_model": OPENROUTER_TTS_MODELS.strip().split(',')[0],
        "openrouter_max_token": 16384,  # 最大输出16k
    },
    "opper": {
        # opper.ai
        "opper_key": "",
        "opper_model": OPPER_MODELS.split(',')[0],
        "opper_max_token": 16384,
    },
    "runcrate": {
        # runcrate.ai
        "runcrate_key": "",
        "runcrate_model": RUNCRATE_MODELS.split(',')[0],
        "runcrate_max_token": 16384,
    },
    "siliconflow": {
        # 硅基流动
        "siliconflow_key": "",
        "siliconflow_reasoning_effort":"none",
        "siliconflow_model": SILICONFLOW_MODELS.split(',')[0],
        "siliconflow_tts_model": SILICONFLOW_TTS_MODELS.strip().split(',')[0],
        "siliconflow_max_token": 16384,  # 最大输出16k
    },
    "xiaomi": {
        # 小米 mimo
        "xiaomi_key": "",
        "xiaomi_tts_model": XIAOMI_TTS_MODELS.split(',')[0],
        "xiaomi_reasoning_effort":"none",
        "xiaomi_model": XIAOMI_MODELS.split(',')[0],
        "xiaomi_max_token": 16384,
    },
    "zhipuai": {
        # 智谱AI
        "zhipuai_key": "",
        "zhipuai_reasoning_effort":"none",
        "zhipuai_model": ZHIPUAI_MODELS.split(',')[0],
        "zhipuai_max_token": 16384,
    },
    "zijiehuoshan": {
        # 字节火山大模型
        "zijiehuoshan_key": "",
        "zijiehuoshan_reasoning_effort":"none",
        "zijiehuoshan_max_token": 16384,
        "zijiehuoshan_model": ZIJIEHUOSHAN_MODELS.split(',')[0],
    },
    "ali": {
        # 阿里机器翻译
        "ali_id": "",
        "ali_key": "",
    },
    "audexum": {
        "audexum_key": "",
    },

    "baidu": {
        # 百度翻译
        "baidu_appid": "",
        "baidu_key": "",
    },
    "chatterbox": {
        # 内置
        "chatterbox_cfg_weight": 0.5,
        "chatterbox_exaggeration": 0.5,
    },
    "chattts": {"chattts_api": "http://127.0.0.1:9966", },
    "clone": {
        # clone-voice
        "clone_api": "http://127.0.0.1:9988",
        "clone_voicelist": "No,clone",
    },
    "confuciustts": {
        "confuciustts_url": "http://127.0.0.1:7860",
    },
    "cosyvoice": {
        "cosyvoice_url": "http://127.0.0.1:8000",
    },
    "deepgram": {
        # deepgram.com
        "deepgram_key": "",
    },
    "deepl": {
        # deepl
        "deepl_key": "",
        "deepl_api": "",
        "deepl_gid": "",
    },
    "deeplx": {
        # deeplx
        "deeplx_key": "",
        "deeplx_api": "http://127.0.0.1:1188",
    },
    "doubao2": {
        "doubao2_appid": "",
        "doubao2_access": "",
    },
    "elevenlabstts": {
        # elevenlabs.io
        "elevenlabstts_key": "",
        "elevenlabs_tts_model": ELEVENLABS_TTS_MODELS.split(',')[0],
    },
    "fishtts": {
        "fishtts_url": "http://127.0.0.1:8080/v1/tts",
    },
    "gradiowin": {
        "index_url": "http://127.0.0.1:7860",
        "index_version": 1,
        "index_emo_vector": "",
        "index_emo_weight": 0.65,
        "index_role_emotions": "",
        "voxcpm_url": "http://127.0.0.1:7860",
        "voxcpm_version": "v2",
        "firered3tts_url": "http://127.0.0.1:7860",
        "spark_url": "http://127.0.0.1:7860",
    },
    "gptsovits": {
        "gptsovits_url": "http://127.0.0.1:9880",
        "gptsovits_role": "",
        "gptsovits_isv2": True,
    },
    "kokoro": {
        # 本地 kokoro api
        "kokoro_api": "http://127.0.0.1:5066",
    },
    "libre": {
        # libre
        "libre_key": "",
        "libre_api": "",
    },
    "parakeet": {
        # 本地 parakeet api
        "parakeet_api": "",
    },
    "qwenttslocal": {
        # 本地 qwen-tts3 提示词
        "qwenttslocal_prompt": "",
    },
    "recognapi": {
        # 自定义语音识别api
        "recognapi_url": "",
        "recognapi_key": "",
    },
    "sttapi": {
        "sttapi_url": "http://127.0.0.1:9977",
    },
    "tencent": {
        # 腾讯翻译
        "tencent_key": "",
        "tencent_SecretId": "",
        "tencent_termlist": "",
    },
    "transapi": {
        # 自定义翻译 api
        "transapi_url": "",
        "transapi_key": "",
    },
    "ttsapi": {
        # 自定义 TTS API
        "ttsapi_url": "",
        "ttsapi_voice_role": "",
        "ttsapi_extra": "123456",
    },

    "whisperxapi": {
        # 本地 whisperx api
        "whisperxapi_api": "http://127.0.0.1:9092",
    },
    "worldrouter": {
        "worldrouter_key": "",
        "worldrouter_model": WORLDROUTER_MODELS.split(',')[0],
        "worldrouter_max_token": 16384,
    },
    "xaitts": {
        # x.ai tts
        "xaitts_key": "",
    },
    "zijierecognmodel": {
        # 字节火山语音识别大模型极速版
        "zijierecognmodel_appid": "",
        "zijierecognmodel_key": "",
    },
}

from videotrans.configure.constants import CLOUDGPU_MODELS

_default["cloudgpu"] = {
    # cloudgpu.app
    "cloudgpu_key": "",
    "cloudgpu_model": CLOUDGPU_MODELS.split(',')[0],
    "cloudgpu_max_token": 16384,
}

from videotrans.configure.constants import STANDARDCOMPUTE_MODELS

_default["standardcompute"] = {
    # standardcompute.com
    "standardcompute_key": "",
    "standardcompute_model": STANDARDCOMPUTE_MODELS.split(',')[0],
    "standardcompute_max_token": 16384,
}

from videotrans.configure.constants import UBERLLM_MODELS

_default["uberllm"] = {
    # martllm.com
    "uberllm_key": "",
    "uberllm_model": UBERLLM_MODELS.split(',')[0],
    "uberllm_max_token": 16384,
}

from videotrans.configure.constants import REQUESTY_MODELS

_default["requesty"] = {
    # requesty.ai
    "requesty_key": "",
    "requesty_model": REQUESTY_MODELS.split(',')[0],
    "requesty_max_token": 16384,
}

from videotrans.configure.constants import TRUSTEDROUTER_MODELS

_default["trustedrouter"] = {
    # trustedrouter.com
    "trustedrouter_key": "",
    "trustedrouter_model": TRUSTEDROUTER_MODELS.split(',')[0],
    "trustedrouter_max_token": 16384,
}

_default["openllm"] = {
    # openllm.sh: cloud https://www.openllm.sh/v1 with a key, or a local daemon http://127.0.0.1:8787/v1 (no key)
    "openllm_api": "https://www.openllm.sh/v1",
    "openllm_key": "",
    "openllm_model": "plus",
    "openllm_max_token": 16384,
}

from videotrans.configure.constants import AIGROW_MODELS

_default["aigrow"] = {
    # aigrow.gg
    "aigrow_key": "",
    "aigrow_model": AIGROW_MODELS.split(',')[0],
    "aigrow_max_token": 16384,
}

from videotrans.configure.constants import TEAMOROUTER_MODELS

_default["teamorouter"] = {
    # teamorouter.com
    "teamorouter_key": "",
    "teamorouter_model": TEAMOROUTER_MODELS.split(',')[0],
    "teamorouter_max_token": 16384,
}
from videotrans.configure.constants import ONOMEO_MODELS

_default["onomeo"] = {
    # onomeo.com
    "onomeo_key": "",
    "onomeo_model": ONOMEO_MODELS.split(',')[0],
    "onomeo_max_token": 8192,
}
from videotrans.configure.constants import STRAITLY_MODELS

_default["straitly"] = {
    # straitly.ai
    "straitly_key": "",
    "straitly_model": STRAITLY_MODELS.split(',')[0],
    "straitly_max_token": 16384,
}

from videotrans.configure.constants import LLMTR_MODELS

_default["llmtr"] = {
    # llmtr.com
    "llmtr_key": "",
    "llmtr_model": LLMTR_MODELS.split(',')[0],
    "llmtr_max_token": 16384,
}

from videotrans.configure.constants import ATMOROUTER_MODELS

_default["atmorouter"] = {
    # atmorouter.dev
    "atmorouter_key": "",
    "atmorouter_model": ATMOROUTER_MODELS.split(',')[0],
    "atmorouter_max_token": 8192,
}

from videotrans.configure.constants import MORSE_MODELS, OPENDESIGNGO_MODELS, IMPACTRELAY_MODELS, TOPXAI_MODELS, INFER_MODELS, HOPSCOTCH_MODELS, DORY2METAL_MODELS, AIRUB_MODELS, ATLARA_MODELS, RUAPI_MODELS

_default["morse"] = {
    # trymorse.ai
    "morse_key": "",
    "morse_model": MORSE_MODELS.split(',')[0],
    "morse_max_token": 16384,
}

_default["opendesigngo"] = {
    # go.open-design.ai
    "opendesigngo_key": "",
    "opendesigngo_model": OPENDESIGNGO_MODELS.split(',')[0],
    "opendesigngo_max_token": 16384,
}

_default["impactrelay"] = {
    # impact-relay.com
    "impactrelay_key": "",
    "impactrelay_model": IMPACTRELAY_MODELS.split(',')[0],
    "impactrelay_max_token": 16384,
}

_default["topxai"] = {
    # api.topxai.xyz
    "topxai_key": "",
    "topxai_model": TOPXAI_MODELS.split(',')[0],
    "topxai_max_token": 16384,
}
_default["hopscotch"] = {
    # hopscotchlabs.ai
    "hopscotch_key": "",
    "hopscotch_model": HOPSCOTCH_MODELS.split(',')[0],
    "hopscotch_max_token": 16384,
}
_default["dory2metal"] = {
    # github.com/maralski/dory2-metal, local, no key
    "dory2metal_api": "http://127.0.0.1:8427/v1",
    "dory2metal_model": DORY2METAL_MODELS.split(',')[0],
    "dory2metal_max_token": 8192,
}
_default["ruapi"] = {
    # ruapi.ai
    "ruapi_key": "",
    "ruapi_model": RUAPI_MODELS.split(',')[0],
    "ruapi_max_token": 16384,
}
_default["airub"] = {
    # airub.ru
    "airub_key": "",
    "airub_model": AIRUB_MODELS.split(',')[0],
    "airub_max_token": 16384,
}
_default["atlara"] = {
    # atlara.ai
    "atlara_key": "",
    "atlara_model": ATLARA_MODELS.split(',')[0],
    "atlara_max_token": 16384,
}

_default["lokutor"] = {
    # lokutor.com tts
    "lokutor_key": "",
}

_default["aniwaffle"] = {
    # aniwaffle.com tts
    "aniwaffle_key": "",
    "aniwaffle_tts_model": ANIWAFFLE_TTS_MODELS.split(',')[0],
}

_default["infer"] = {
    # infer.flow7.org
    "infer_key": "",
    "infer_model": INFER_MODELS.split(',')[0],
    "infer_max_token": 16384,
}


# todo: 根据 name 返回配置dict???
# 返回默认值
def channel_default_params(name=None) -> Dict[str, Any]:
    if name:
        return _default.get(name)
    return {k: v for d in _default.values() for k, v in d.items()}
