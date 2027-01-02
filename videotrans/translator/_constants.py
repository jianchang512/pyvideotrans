from videotrans.configure.config import tr
from videotrans import ChannelProvider

"""
如果想新增渠道
1. 定义一个常量，值为以下递增的序号
2. 在 ID_NAME_DICT 中新增一个键值对，键为新增的常量，值是 ChannelProvider 实例
3. 当前目录下定义一个实际实现代码文件，可直接复制已有渠道文件
"""

GOOGLE_INDEX = 0
MICROSOFT_INDEX = 1
M2M100_INDEX = 2
LLAMA_CPP_INDEX = 3

CHATGPT_INDEX = 4
DEEPSEEK_INDEX = 5
GEMINI_INDEX = 6
ZHIPUAI_INDEX = 7
AZUREGPT_INDEX = 8
LOCALLLM_INDEX = 9

OPENROUTER_INDEX = 10
SILICONFLOW_INDEX = 11

BAILIAN_INDEX = 12
ZIJIE_INDEX = 13

XIAOMI_INDEX = 14
MINIMAX_INDEX = 15
CAMB_INDEX = 16

DEEPL_INDEX = 17
DEEPLX_INDEX = 18
BAIDU_INDEX = 19
ALI_INDEX = 20

LIBRE_INDEX = 21
TENCENT_INDEX = 22
TRANSAPI_INDEX = 23


AI302_INDEX = 24
LITELLM_INDEX = 25

API_ROUTE_INDEX = 26
CHEAPERINFERENCE_INDEX = 27
INFISTAR_INDEX = 28
ATLASCLOUD_INDEX = 29
OPPER_INDEX = 30
RUNCRATE_INDEX = 31
CLOUDGPU_INDEX = 32
WORLDROUTER_INDEX = 33
STANDARDCOMPUTE_INDEX = 34
UBERLLM_INDEX = 35
REQUESTY_INDEX = 36
TRUSTEDROUTER_INDEX = 37
OPENLLM_INDEX = 38
AIGROW_INDEX = 39
TEAMOROUTER_INDEX = 40
ONOMEO_INDEX = 41
LLMTR_INDEX = 42
STRAITLY_INDEX = 43
ATMOROUTER_INDEX = 44
MORSE_INDEX = 45
OPENDESIGNGO_INDEX = 46
IMPACTRELAY_INDEX = 47
ATLARA_INDEX = 48
AIRUB_INDEX = 49
RUAPI_INDEX = 50
HOPSCOTCH_INDEX = 51
INFER_INDEX = 52
BF16_INDEX = 53
TOPXAI_INDEX = 54
QUICKSILVERPRO_INDEX = 55

# AI 翻译渠道
AI_TRANS_CHANNELS = [
    API_ROUTE_INDEX,
    LITELLM_INDEX,
    CHATGPT_INDEX,
    LOCALLLM_INDEX,
    ZIJIE_INDEX,
    AZUREGPT_INDEX,
    GEMINI_INDEX,
    AI302_INDEX,
    ZHIPUAI_INDEX,
    SILICONFLOW_INDEX,
    DEEPSEEK_INDEX,
    OPENROUTER_INDEX,
    MINIMAX_INDEX,
    XIAOMI_INDEX,
    LLAMA_CPP_INDEX,
    CAMB_INDEX,
    CHEAPERINFERENCE_INDEX,
    INFISTAR_INDEX,
    ATLASCLOUD_INDEX,
    OPPER_INDEX,
    RUNCRATE_INDEX,
    CLOUDGPU_INDEX,
    WORLDROUTER_INDEX,
    STANDARDCOMPUTE_INDEX,
    UBERLLM_INDEX,
    REQUESTY_INDEX,
    TRUSTEDROUTER_INDEX,
    OPENLLM_INDEX,
    AIGROW_INDEX,
    TEAMOROUTER_INDEX,
    ONOMEO_INDEX,
    ATMOROUTER_INDEX,
    LLMTR_INDEX,
    STRAITLY_INDEX,
    MORSE_INDEX,
    OPENDESIGNGO_INDEX,
    IMPACTRELAY_INDEX,
    TOPXAI_INDEX,
    BF16_INDEX,
    INFER_INDEX,
    HOPSCOTCH_INDEX,
    ATLARA_INDEX,
    AIRUB_INDEX,    
    RUAPI_INDEX,
    QUICKSILVERPRO_INDEX,
]

SHOW_MODEL_LIST=AI_TRANS_CHANNELS
# 渠道id对应的设置窗口和sk键名,
# key_name: 存储 SK 或 api url的键，通过 app_cfg.params 调用，如果不存在该值，在使用时报错未填写
# win: 对应 winform 包中的文件名及 ui 包中的文件名，用于调用打开设置窗口
# imp 为该渠道实际代码文件，位于当前目录下

ID_NAME_DICT = {
    GOOGLE_INDEX: ChannelProvider(tr('Google'),
                                  imp="._google"),
    MICROSOFT_INDEX: ChannelProvider(tr('Microsoft'),
                                     imp="._microsoft"),
    M2M100_INDEX: ChannelProvider(f'M2M100({tr("Built-in")})',
                                  imp="._m2m100"),
    LLAMA_CPP_INDEX: ChannelProvider(f'LLama.cpp({tr("Built-in")})',
                                 imp="._llama"),

    CHATGPT_INDEX: ChannelProvider(tr('OpenAI ChatGPT'),
                                   key_name="chatgpt_key",
                                   win="chatgpt",
                                   imp="._chatgpt"),
    DEEPSEEK_INDEX: ChannelProvider("DeepSeek",
                                    key_name="deepseek_key",
                                    win="deepseek",
                                    imp="._deepseek"),
    GEMINI_INDEX: ChannelProvider("Gemini AI",
                                  key_name="gemini_key",
                                  win="gemini",
                                  imp="._gemini"),
    ZHIPUAI_INDEX: ChannelProvider(tr('Zhipu AI'),
                                   key_name="zhipuai_key",
                                   win="zhipuai",
                                   imp="._zhipuai"),
    AZUREGPT_INDEX: ChannelProvider("Azure AI",
                                    key_name="azure_key",
                                    win="azure",
                                    imp="._azure"),
    LOCALLLM_INDEX: ChannelProvider(tr('Local LLM API'),
                                    key_name="localllm_api",
                                    win="localllm",
                                    imp="._localllm"),

    OPENROUTER_INDEX: ChannelProvider("OpenRouter",
                                      key_name="openrouter_key",
                                      win="openrouter",
                                      imp="._openrouter"),
    SILICONFLOW_INDEX: ChannelProvider(tr('SiliconFlow'),
                                       key_name="siliconflow_key",
                                       win="siliconflow",
                                       imp="._siliconflow"),


    BAILIAN_INDEX: ChannelProvider(tr('Ali-Bailian'),
                                  key_name="bailian_key",
                                  win="bailian",
                                  imp="._bailian"),
    ZIJIE_INDEX: ChannelProvider(tr('VolcEngine LLM'),
                                 key_name="zijiehuoshan_key",
                                 win="zijiehuoshan",
                                 imp="._huoshan"),

    TENCENT_INDEX: ChannelProvider(tr('Tencent'),
                                   key_name="tencent_key",
                                   win="tencent",
                                   imp="._tencent"),
    BAIDU_INDEX: ChannelProvider(tr('Baidu'),
                                 key_name="baidu_key",
                                 win="baidu",
                                 imp="._baidu"),
    DEEPL_INDEX: ChannelProvider("DeepL",
                                 key_name="deepl_key",
                                 win="deepl",
                                 imp="._deepl"),
    DEEPLX_INDEX: ChannelProvider("DeepLx",
                                  key_name="deeplx_api",
                                  win="deeplx",
                                  imp="._deeplx"),
    ALI_INDEX: ChannelProvider(tr('Alibaba Machine Translation'),
                               key_name="ali_key",
                               win="ali",
                               imp="._ali"),

    LIBRE_INDEX: ChannelProvider(f"{tr('LibreTranslate')}({tr('Local')}API)",
                                 key_name="libre_api",
                                 win="libre",
                                 imp="._libre"),
    MINIMAX_INDEX: ChannelProvider("MiniMax AI",
                                   key_name="minimaxi_key",
                                   win="minimaxi",
                                   imp="._minimaxi"),
    XIAOMI_INDEX: ChannelProvider(tr("XiaoMi"),
                                  key_name="xiaomi_key",
                                  win="xiaomi",
                                  imp="._xiaomi"),
    CAMB_INDEX: ChannelProvider("CAMB.ai",
                                key_name="camb_api_key",
                                win="camb",
                                imp="._camb"),
    TRANSAPI_INDEX: ChannelProvider(tr('Customized API'),
                                    key_name="transapi_url",
                                    win="transapi",
                                    imp="._transapi"),
    AI302_INDEX: ChannelProvider("302.ai",
                                 key_name="ai302_key",
                                 win="ai302",
                                 imp="._ai302"),
    LITELLM_INDEX: ChannelProvider("LiteLLM",
                                   key_name="litellm_key",
                                   win="litellm",
                                   imp="._litellm"),
    API_ROUTE_INDEX: ChannelProvider("API Route",
                                     key_name="api_route_key",
                                     win="api_route",
                                     imp="._api_route"),
    CHEAPERINFERENCE_INDEX: ChannelProvider("Cheaper Inference",
                                            key_name="cheaperinference_key",
                                            win="cheaperinference",
                                            imp="._cheaperinference"),
    INFISTAR_INDEX: ChannelProvider("Infistar",
                                    key_name="infistar_key",
                                    win="infistar",
                                    imp="._infistar"),
    ATLASCLOUD_INDEX: ChannelProvider("Atlas Cloud",
                                      key_name="atlascloud_key",
                                      win="atlascloud",
                                      imp="._atlascloud"),
    OPPER_INDEX: ChannelProvider("Opper",
                                 key_name="opper_key",
                                 win="opper",
                                 imp="._opper"),
    RUNCRATE_INDEX: ChannelProvider("Runcrate",
                                    key_name="runcrate_key",
                                    win="runcrate",
                                    imp="._runcrate"),
    CLOUDGPU_INDEX: ChannelProvider("CloudGPU",
                                    key_name="cloudgpu_key",
                                    win="cloudgpu",
                                    imp="._cloudgpu"),
    WORLDROUTER_INDEX: ChannelProvider("WorldRouter",
                                       key_name="worldrouter_key",
                                       win="worldrouter",
                                       imp="._worldrouter"),
    STANDARDCOMPUTE_INDEX: ChannelProvider("Standard Compute",
                                           key_name="standardcompute_key",
                                           win="standardcompute",
                                           imp="._standardcompute"),
    UBERLLM_INDEX: ChannelProvider("MartLLM",
                                   key_name="uberllm_key",
                                   win="uberllm",
                                   imp="._uberllm"),
    REQUESTY_INDEX: ChannelProvider("Requesty",
                                    key_name="requesty_key",
                                    win="requesty",
                                    imp="._requesty"),
    TRUSTEDROUTER_INDEX: ChannelProvider("TrustedRouter",
                                         key_name="trustedrouter_key",
                                         win="trustedrouter",
                                         imp="._trustedrouter"),
    OPENLLM_INDEX: ChannelProvider("OpenLLM",
                                   key_name="openllm_api",
                                   win="openllm",
                                   imp="._openllm"),
    AIGROW_INDEX: ChannelProvider("AIGROW",
                                  key_name="aigrow_key",
                                  win="aigrow",
                                  imp="._aigrow"),
    TEAMOROUTER_INDEX: ChannelProvider("TeamoRouter",
                                       key_name="teamorouter_key",
                                       win="teamorouter",
                                       imp="._teamorouter"),
    ONOMEO_INDEX: ChannelProvider("onomeo",
                                  key_name="onomeo_key",
                                  win="onomeo",
                                  imp="._onomeo"),
    LLMTR_INDEX: ChannelProvider("LLMTR",
                                 key_name="llmtr_key",
                                 win="llmtr",
                                 imp="._llmtr"),
    STRAITLY_INDEX: ChannelProvider("Straitly",
                                    key_name="straitly_key",
                                    win="straitly",
                                    imp="._straitly"),
  ATMOROUTER_INDEX: ChannelProvider("AtmoRouter",
                                      key_name="atmorouter_key",
                                      win="atmorouter",
                                      imp="._atmorouter"),
    MORSE_INDEX: ChannelProvider("Morse",
                                 key_name="morse_key",
                                 win="morse",
                                 imp="._morse"),
    OPENDESIGNGO_INDEX: ChannelProvider("OpenDesign Go",
                                        key_name="opendesigngo_key",
                                        win="opendesigngo",
                                        imp="._opendesigngo"),
    IMPACTRELAY_INDEX: ChannelProvider("Impact Relay",
                                       key_name="impactrelay_key",
                                       win="impactrelay",
                                       imp="._impactrelay"),
    ATLARA_INDEX: ChannelProvider("Atlara",
                                  key_name="atlara_key",
                                  win="atlara",
                                  imp="._atlara"),
    AIRUB_INDEX: ChannelProvider("airub",
                                 key_name="airub_key",
                                 win="airub",
                                 imp="._airub"),
    RUAPI_INDEX: ChannelProvider("RuAPI",
                                 key_name="ruapi_key",
                                 win="ruapi",
                                 imp="._ruapi"),
    HOPSCOTCH_INDEX: ChannelProvider("Hopscotch",
                                     key_name="hopscotch_key",
                                     win="hopscotch",
                                     imp="._hopscotch"),    
    INFER_INDEX: ChannelProvider("Infer",
                                 key_name="infer_key",
                                 win="infer",
                                 imp="._infer"),
    BF16_INDEX: ChannelProvider("bf16.ai",
                                key_name="bf16_key",
                                win="bf16",
                                imp="._bf16"),
    TOPXAI_INDEX: ChannelProvider("TopxAI",
                                  key_name="topxai_key",
                                  win="topxai",
                                  imp="._topxai"),
    QUICKSILVERPRO_INDEX: ChannelProvider("QuickSilver Pro",
                                          key_name="quicksilverpro_key",
                                          win="quicksilverpro",
                                          imp="._quicksilverpro"),
}

# 菜单--工具/选项--高级选项-通用设置--LLM纠错所用渠道的显示数据
LLM_CONCERT_DICT = [
    {"name": tr("OpenAI ChatGPT"), "api_key_name": "chatgpt_key", "id": CHATGPT_INDEX},
    {"name": "DeepSeek", "api_key_name": "deepseek_key", "id": DEEPSEEK_INDEX},
    {"name": "302.AI", "api_key_name": "ai302_key", "id": AI302_INDEX},
    {"name": "Azure", "api_key_name": "azure_key", "id": AZUREGPT_INDEX},
    {"name": tr("VolcEngine LLM"), "api_key_name": "zijiehuoshan_key", "id": ZIJIE_INDEX},
    {"name": tr("Local LLM API"), "api_key_name": "localllm_api", "id": LOCALLLM_INDEX},
    {"name": "MiniMax AI", "api_key_name": "minimaxi_key", "id": MINIMAX_INDEX},
    {"name": "OpenRouter", "api_key_name": "openrouter_key", "id": OPENROUTER_INDEX},
    {"name": tr("SiliconFlow"), "api_key_name": "siliconflow_key", "id": SILICONFLOW_INDEX},
    {"name": tr("XiaoMi"), "api_key_name": "xiaomi_key", "id": XIAOMI_INDEX},
    {"name": tr("Zhipu AI"), "api_key_name": "zhipuai_key", "id": ZHIPUAI_INDEX},
    {"name": "API Route", "api_key_name": "api_route_key", "id": API_ROUTE_INDEX},
    {"name": "Cheaper Inference", "api_key_name": "cheaperinference_key", "id": CHEAPERINFERENCE_INDEX},
    {"name": "Infistar", "api_key_name": "infistar_key", "id": INFISTAR_INDEX},
]

ID_NAME_DICT = dict(sorted(ID_NAME_DICT.items(), key=lambda item: item[0]))
TRANSLASTE_NAME_LIST = [it.name for it in ID_NAME_DICT.values()]
