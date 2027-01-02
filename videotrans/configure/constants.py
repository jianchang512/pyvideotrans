from ._languages_dict import LISTEN_TEXT, LANGUAGE_M2M100, LANGUAGE_FIRERED3, LANG_CODE, SUBTITLE_CODE, SUBTITLE_CODE_B
import platform
# 支持的视频格式
VIDEO_EXTS = ["mp4", "mkv", "mpeg", "avi", "mov", "mts", "webm", "ogg", "ts", "flv", "wmv"]
# 支持的音频格式
AUDIO_EXITS = ["mp3", "wav", "aac", "flac", "m4a", "ogg", "wma"]

IS_MAC_INTEL=platform.system()=='Darwin' and "x86_64" in str(platform.machine())

# -----------语音识别模型-----------------
FASTER_MODELS_DICT = {
    "tiny.en": "Systran/faster-whisper-tiny.en",
    "tiny": "Systran/faster-whisper-tiny",
    "base.en": "Systran/faster-whisper-base.en",
    "base": "Systran/faster-whisper-base",
    "small.en": "Systran/faster-whisper-small.en",
    "small": "Systran/faster-whisper-small",
    "medium.en": "Systran/faster-whisper-medium.en",
    "medium": "Systran/faster-whisper-medium",
    "large-v1": "Systran/faster-whisper-large-v1",
    "large-v2": "Systran/faster-whisper-large-v2",
    "large-v3": "Systran/faster-whisper-large-v3",
    "large": "Systran/faster-whisper-large-v3",
    "distil-large-v2": "Systran/faster-distil-whisper-large-v2",
    "distil-medium.en": "Systran/faster-distil-whisper-medium.en",
    "distil-small.en": "Systran/faster-distil-whisper-small.en",
    "distil-large-v3": "Systran/faster-distil-whisper-large-v3",
    "distil-large-v3.5": "distil-whisper/distil-large-v3.5-ct2",
    "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
    "turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
}
FUN_ASR_MODELS = 'Fun-ASR-Nano-2512,Fun-ASR-MLT-Nano-2512,paraformer-zh,SenseVoiceSmall'
QWEN_ASR_LOCAL_MODELS = '1.7B,0.6B'
ELEVENLABS_ASR_MODELS = 'scribe_v2'
DEEPGRAM_ASR_MODELS = "nova-3,nova-2,whisper-large"
GEMINI_ASR_MODELS = "gemini-3.5-transcribe"
QWEN_ASR_MODELS = 'qwen3-asr-flash,qwen-audio-3.0-asr-flash,fun-asr-flash-2026-06-15'
OPENAIRECOGNAPI_MODELS = "whisper-1,gpt-transcribe,gpt-4o-transcribe,gpt-4o-mini-transcribe,gpt-4o-transcribe-diarize"
# OpenRouter app attribution headers, sent with every OpenRouter request (speech recognition, translation, dubbing)
# https://openrouter.ai/docs/app-attribution
OPENROUTER_APP_HEADERS = {"HTTP-Referer": "https://pyvideotrans.com", "X-Title": "pyVideoTrans"}
OPENROUTER_ASR_MODELS = "microsoft/mai-transcribe-2,microsoft/mai-transcribe-1.5,nvidia/nemotron-3.5-asr-streaming-multilingual-0.6b,nvidia/parakeet-tdt-0.6b-v3,mistralai/voxtral-small-24b-2507-stt,mistralai/voxtral-mini-3b-2507,mistralai/voxtral-mini-transcribe,qwen/qwen3-asr-1.7b,qwen/qwen3-asr-0.6b,qwen/qwen-audio-3.1-asr-flash,openai/gpt-4o-mini-transcribe,openai/gpt-transcribe,openai/whisper-large-v3-turbo,openai/whisper-large-v3,openai/gpt-4o-transcribe,openai/whisper-1,fish-audio/transcribe-1,x-ai/grok-stt-2.0,deepgram/nova-3,meta/muse-voice-transcribe-1.0,elevenlabs/scribe-v2,google/gemini-3.5-transcribe,microsoft/mai-transcribe-2.5,assemblyai/universal-3-6-pro,mistralai/voxtral-mini-transcribe-3-0,cohere/transcribe-2,nvidia/nemotron-3.5-transcribe"
CAMBAI_ASR_MODELS = 'mars-flash,mars-pro,mars-instruct'
SILICONFLOW_ASR_MODELS = "XingChenAGI/XingChenGSR-V1.0,XingChenAGI/XingChenASR-V3.2-Ultra,Qwen/Qwen3-ASR-1.7B,XingChenAGI/XingChenASR-V3.2,FunAudioLLM/SenseVoiceSmall"
WHISPER_MODELS = "tiny,tiny.en,base,base.en,small,small.en,medium,medium.en,large-v3-turbo,large-v1,large-v2,large-v3,distil-large-v3,distil-large-v3.5"
OPENAI_WHISPER_MODELS = "tiny,tiny.en,base,base.en,small,small.en,medium,medium.en,large-v3-turbo,large-v1,large-v2,large-v3"
MINIMAX_ASR_MODELS = "asr-1.0"
XIAOMO_ASR_MODELS = "mimo-v2.5-asr"
ZHIPUAI_ASR_MODELS = "glm-asr-2512"

# crispasr 虽支持模型众多，但不同模型支持参数不同、行为不同，例如是否支持模型原生字级时间戳输出、是否支持长音频输入等差异过大，简单起见仅支持 whisper变体及如下：均为原生支持字级时间戳模型，识别后据此重新断句
CRISPASR_MODEL_MAP={
    "cohere-transcribe-2.0-nano":{
        "url":"/cstr/cohere-transcribe-2.0-nano-GGUF/resolve/main/cohere-transcribe-2-nano-q8_0.gguf?download=true",
        "file":"cstr/cohere-transcribe-2-nano-q8_0.gguf"
    },
    "cohere-transcribe-2.0":{
        "url":"/cstr/cohere-transcribe-2.0-GGUF/resolve/main/cohere-transcribe-2-q8_0.gguf?download=true",
        "file":"cstr/cohere-transcribe-2-q8_0.gguf"
    },
    "parakeet-tdt-0.6b-v3":{
        "url":"/cstr/parakeet-tdt-0.6b-v3-GGUF/resolve/main/parakeet-tdt-0.6b-v3-q8_0.gguf?download=true",
        "file":"cstr/parakeet-tdt-0.6b-v3-q8_0.gguf"
    },
    "parakeet-tdt-Japanese":{
        "url":"/cstr/parakeet-tdt-0.6b-ja-GGUF/resolve/main/parakeet-tdt-0.6b-ja-q8_0.gguf?download=true",
        "file":"cstr/parakeet-tdt-0.6b-ja-q8_0.gguf"
    },
    "reazonspeech-nemo-v2-Japanese":{
        "url":"/cstr/reazonspeech-nemo-v2-GGUF/resolve/main/reazonspeech-nemo-v2-q8_0.gguf?download=true",
        "file":"cstr/reazonspeech-nemo-v2-q8_0.gguf"
    }
}

CRISPASR_MODELS = f"{','.join(list(CRISPASR_MODEL_MAP.keys()))},ggml-tiny.bin,ggml-base.bin,ggml-small.bin,ggml-medium.bin,ggml-large-v1.bin,ggml-large-v2.bin,ggml-large-v3.bin,ggml-large-v3-turbo.bin"

AUDIOCPP_ASR_MODELS = {
    "fun_asr_nano": {
        "url": "/FunAudioLLM/Fun-ASR-Nano-2512-GGUF/resolve/main/fun-asr-nano-2512-q8_0.gguf?download=true",  # 下载地址
        "file": "Fun-ASR-Nano-2512-GGUF/fun-asr-nano-2512-q8_0.gguf",  # 本地模型位置
        "languages": ["zh", "en", "ja", "yue"],
        "allow_language_tag": True,  # 有些模型不支持使用 language标签
        "max_tokens": 1024,
        "audio_chunk_mode": "none"
    },
    "qwen3_asr": {
        "url": "/audio-cpp/audio.cpp-gguf/resolve/main/Qwen3-ASR-1.7B-GGUF/qwen3-asr-1.7b-q8_0.gguf?download=true",
        "languages": ["zh", "en", "yue", "ar", "de", "fr", "es", "pt", "id", "it", "ko", "ru", "th", "vi", "ja", "tr",
                      "hi", "ms", "nl", "sv", "da", "fi", "pl", "cs", "fil", "fa", "el", "hu", "mk", "ro"],
        "allow_language_tag": True,
        "file": "Qwen3-ASR-1.7B-GGUF/qwen3-asr-1.7b-q8_0.gguf",
        "max_tokens": 1024,
        "audio_chunk_mode": "none"
    },
    "sense_asr": {
        "url": "/FunAudioLLM/SenseVoiceSmall-GGUF-audiocpp/resolve/main/sensevoice-small-q8-audiocpp-v1.gguf?download=true",
        "file": "SenseVoice-Small-GGUF/sensevoice-small-q8-audiocpp-v1.gguf",
        "languages": ["zh", "en", "yue", "ja", "ko", "pt", "ru", "es", "it", "fr", "de", "nl", "pl", "tr", "ar", "hi",
                      "vi", "th", "id", "ms", "fa"],
        "audio_chunk_mode": "none",
        "allow_language_tag": True,
    },
    "cohere_asr2:nano": {
        "url": "/audio-cpp/audio.cpp-gguf/resolve/main/Cohere-Transcribe-2-GGUF/cohere-transcribe-2.0-nano-q8_0.gguf?download=true",
        "file": "Cohere-Transcribe-2-GGUF/cohere-transcribe-2.0-nano-q8_0.gguf",
        "languages": ["ar", "zh", "nl", "en", "fr", "de", "el", "it", "ja", "ko", "pl", "pt", "es","vi"],
        "audio_chunk_mode": "none",
        "allow_language_tag": True,
        "max_tokens": 1024
    },
    "cohere_asr2": {
        "url": "/audio-cpp/audio.cpp-gguf/resolve/main/Cohere-Transcribe-2-GGUF/cohere-transcribe-2.0-q8_0.gguf?download=true",
        "file": "Cohere-Transcribe-2-GGUF/cohere-transcribe-2.0-q8_0.gguf",
        "languages": ["ar", "zh", "nl", "en", "fr", "de", "el", "it", "ja", "ko", "pl", "pt", "es","vi"],
        "audio_chunk_mode": "none",
        "allow_language_tag": True,
        "max_tokens": 1024
    },
    "confucius4_r2t2": {
        "url": "/davidxifeng/Confucius4-R2T2-gguf/resolve/main/r2t2-q8_0.gguf?download=true",
        "file": "Confucius4-R2T2-GGUF/r2t2-q8_0.gguf",
        "languages": ["zh", "en", "ja", "ko", "de", "fr", "th","id", "vi", "es", "pt", "it", "ru", "ms"],
        "audio_chunk_mode": "none",
        "allow_language_tag": True
    },


    "moss_transcribe_diarize": {
        "url": "/audio-cpp/audio.cpp-gguf/resolve/main/MOSS-Transcribe-Diarize-GGUF/moss-transcribe-diarize-q8_0.gguf?download=true",
        "allow_language_tag": False,
        "file": "MOSS-Transcribe-Diarize-GGUF/moss-transcribe-diarize-q8_0.gguf",
        "max_tokens": 1024
    },
    "parakeet_tdt": {
        "url": "/audio-cpp/audio.cpp-gguf/resolve/main/Parakeet-TDT-0.6B-v3-GGUF/parakeet-tdt-0.6b-v3-q8_0.gguf?download=true",
        "languages": ["bg", "hr", "cs", "da", "nl", "en", "et", "fi", "fr", "de", "el", "hu", "it", "lv", "lt", "mt",
                      "pl", "pt", "ro", "sk", "sl", "es", "sv", "ru", "uk"],
        "allow_language_tag": False,
        "file": "Parakeet-TDT-0.6B-v3-GGUF/parakeet-tdt-0.6b-v3-q8_0.gguf",
        "audio_chunk_mode": "none",
        "max_tokens": 1024
    },
    "nemotron_asr": {
        "url": "/audio-cpp/audio.cpp-gguf/resolve/main/Nemotron-3.5-ASR-Streaming-0.6B-GGUF/nemotron-3.5-asr-streaming-0.6b-q8_0.gguf?download=true",
        "allow_language_tag": True,
        "file": "Nemotron-3.5-ASR-Streaming-0.6B-GGUF/nemotron-3.5-asr-streaming-0.6b-q8_0.gguf",
        "max_tokens": 1024
    },
    "haas_asr": {
        "url": "/audio-cpp/audio.cpp-gguf/resolve/main/Haas-ja-v1.0-GGUF/haas-ja-v1.0-q8_0.gguf?download=true",  # 下载地址
        "file": "Haas-ja-v1.0-GGUF/haas-ja-v1.0-q8_0.gguf",  # 本地模型位置
        "languages": ["ja"],
        "allow_language_tag": False,  # 有些模型不支持使用 language标签
        "max_tokens": 1024,
        "audio_chunk_mode": "none"
    },
    # info 正常，但实际asr任务报错  no gguf model source in builtin model spec for family 'lfm3_audio'
    # "lfm3_audio":{
    #     "url":"/LiquidAI/LFM3-Audio-2B-GGUF/resolve/main/LFM3-Audio-2B-Q8_0.gguf?download=true", #下载地址
    #     "file":"LFM3-Audio-2B-GGUF/LFM3-Audio-2B-Q8_0.gguf", # 本地模型位置
    #     "languages":["ar", "da", "de", "el", "en", "es", "fi", "fr", "he", "it", "ja", "ko", "nl", "pl", "pt", "sv", "tr", "zh"],
    #     "allow_language_tag":True, # 有些模型不支持使用 language标签
    #     "max_tokens":1024,
    #     "audio_chunk_mode":"none"
    # },
    "vibevoice_asr": {
        "url": "/audio-cpp/audio.cpp-gguf/resolve/main/VibeVoice-ASR-GGUF/vibevoice-asr-q8_0.gguf?download=true",
        "file": "VibeVoice-ASR-GGUF/vibevoice-asr-q8_0.gguf",
        "allow_language_tag": True,
        "audio_chunk_mode": "none",
        "max_tokens": 1024
    }
}
AUDIOCPP_RETURN_TIMESTAMP=['cohere_asr2','cohere_asr2:nano','nemotron_asr','parakeet_tdt']

# ---------文本模型 字幕翻译模型 =====================================
GEMINI_MODELS = "gemini-3.8-flash,gemini-3.7-flash,gemini-3.6-flash,gemini-3.5-flash,gemini-pro-latest,gemini-flash-latest"
BAILIAN_MODELS = "qwen-mt-turbo,qwen-mt-plus,qwen-mt-flash,qwen-mt-lite,qwen3.8-flash,qwen3.8-max,qwen3.7-plus,qwen3.7-flash,qwen3.7-max,qwen3.6-flash,qwen3.5-flash"
CHATGPT_MODELS = "gpt-5.6-sol,gpt-5.6-luna,gpt-5.5,gpt-5.5-pro,gpt-5.4-pro,gpt-5.4,gpt-5.4-mini"
AZURE_MODELS = "gpt-5.5,gpt-5.4-mini, gpt-5.4-nano, gpt-5.4, gpt-5.4-pro,gpt-5.1, gpt-5.1-chat"
LOCALLLM_MODELS = "qwen3.6,deepseek-v4-flash"
ZHIPUAI_MODELS = "glm-5.3,glm-5.2,glm-5.1,glm-5, glm-4.7, glm-4.7-flash, glm-4.6,glm-4.5-flash"
DEEPSEEK_MODELS = "deepseek-flash,deepseek-v4-pro,deepseek-v4-flash"
OPENROUTER_MODELS = "~deepseek/deepseek-flash-latest,~deepseek/deepseek-pro-latest,~openai/gpt-astra-latest,~openai/gpt-sol-latest,~openai/gpt-terra-latest,~openai/gpt-luna-latest,openai/gpt-6-astra,openai/gpt-6-astra-pro,qwen/qwen3.8-max-0902,google/gemini-3.8-flash,anthropic/claude-fable-5.1,tencent/hy4-preview,~z-ai/glm-flash-latest,qwen/qwen3.8-flash,z-ai/glm-5.3-flash,~z-ai/glm-latest,z-ai/glm-5.3,qwen/qwen3.8-27b,google/gemini-3.7-flash"
LITELLM_MODELS = "gpt-6-luna,claude-sonnet-4-6,claude-haiku-4-5,deepseek-chat"
APIROUTE_MODELS = "gpt-5.4-mini,gpt-5.4,claude-sonnet-4-6,deepseek-chat,glm-5"
OPPER_MODELS = "gpt-5.4-mini,claude-sonnet-4-6,gemini-3.8-flash,deepseek-v4-pro,kimi-k3,mistral-large-2512"
RUNCRATE_MODELS = "deepseek-ai/DeepSeek-V4.1-Flash,zai-org/GLM-5.3-Flash,zai-org/GLM-5.3,Qwen/Qwen3.8-Flash,openai/gpt-oss-120b,moonshotai/Kimi-K2.6"
CLOUDGPU_MODELS = "deepseek-v4.1-flash,deepseek-v4-pro,kimi-k3,kimi-k2.6,glm-5.3-flash,glm-5.2,minimax-m3"
# "StandardCompute" is the routed model; the others are pinned ids from https://api.stdcmpt.com/v1/models (2026-11-09).
STANDARDCOMPUTE_MODELS = "StandardCompute,deepseek/deepseek-v4.1-flash,deepseek/deepseek-v4-pro,qwen/qwen3.8-flash,z-ai/glm-5.3,moonshotai/kimi-k3,minimax/minimax-m3,google/gemini-3.8-flash,openai/gpt-5.6-luna,anthropic/claude-sonnet-5.5"
# Public text models: https://router.worldclaw.ai/models (2026-11-09).
# Vendor-prefixed ids from https://api.martllm.com/v1/models (2026-12-26); MartLLM stopped serving Claude and OpenAI GPT chat models on 2026-12-25.
UBERLLM_MODELS = "deepseek/deepseek-v4.1-flash,deepseek/deepseek-v4-pro,qwen/qwen3.5-flash,z-ai/glm-5.4,moonshotai/kimi-k3,qwen/qwen3.7-plus,google/gemini-3.8-flash"
# Vendor-prefixed ids from https://router.requesty.ai/v1/models (2026-11-15), without google/gemini-2.5-flash (shut down 2026-12-01).
REQUESTY_MODELS = "openai/gpt-5.4-mini,openai/gpt-5.4,anthropic/claude-haiku-4-5,anthropic/claude-sonnet-5,google/gemini-3.5-flash,deepseek/deepseek-chat"
# Vendor-prefixed ids from https://api.trustedrouter.com/v1/models (2026-11-15); "trustedrouter/auto" is the routed model; anthropic/claude-sonnet-4.5 replaced by anthropic/claude-sonnet-5.5 (retired 2026-11-30, checked 2026-12-13).
TRUSTEDROUTER_MODELS = "deepseek/deepseek-v4-flash,trustedrouter/auto,deepseek/deepseek-v4-pro,qwen/qwen3.5-flash,openai/gpt-5.4-mini,anthropic/claude-haiku-4.5,anthropic/claude-sonnet-5.5,google/gemini-3.8-flash"
# OpenLLM chain aliases; provider models are listed by GET /v1/models as "<provider>/<model>" (https://docs.openllm.sh).
OPENLLM_MODELS = "lite,plus,ultra"
# Unprefixed ids from https://aigrow.gg/v1/models (2026-12-28), which lists every model with its price and needs no key.
AIGROW_MODELS = "claude-haiku-5.5,gemini-3.8-flash,gpt-6.1-terra,gpt-6-luna,claude-sonnet-5.6,claude-sonnet-5.5,gemini-4-hydrogen,gpt-6.2-sol,grok-4.7,qwen3.8-max,kimi-k3.1-pro,claude-opus-5.6,glm-5.4"
TEAMOROUTER_MODELS = "claude-haiku-5-5,deepseek-v4-flash,gpt-6.1-sol,claude-sonnet-5-5,gemini-4-neon,glm-5.3,kimi-k3,qwen3.8-max"
# Unprefixed ids from https://onomeo.com/models (2026-11-23); deepseek-v4.1-flash and glm-5.3 can be used without a top-up.
ONOMEO_MODELS = "deepseek-v4.1-flash,glm-5.3,claude-haiku-5.5,claude-sonnet-5.5,gpt-6-luna,gemini-3.8-flash,kimi-k3,qwen3.8-max"
# Prefixed ids from https://atmorouter.dev/v1/models (2026-11-27), which is public and needs no key.
ATMOROUTER_MODELS = "zai/glm-5.3,cc/claude-haiku-5-5,cc/claude-sonnet-5-5,cb/kimi-k3"
# Vendor-prefixed ids from https://llmtr.com/v1/models (2026-11-27).
LLMTR_MODELS = "qwen/qwen3.8-flash,qwen/qwen3.8-max,qwen/qwen3.8-27b-free,deepseek/deepseek-v4-pro,zai/glm-5.3-flash,moonshot/kimi-k3,minimax/minimax-m3.1-flash,llmtr/qwen3-8-27b"
# Model ids from https://api.straitly.ai/v1/models (2026-11-26).
STRAITLY_MODELS = "deepseek/deepseek-v4-1-flash-1017,claude-haiku-5-5,claude-sonnet-5-5,gpt-6.1-sol,gpt-6-luna,gemini-3.8-flash,qwen/qwen3.8-max,kimi-k3.1-pro,z-ai/glm-5.3"
# Ids from the public https://inference.trymorse.ai/v1/models (2026-11-30), no key needed to list them.
MORSE_MODELS = "deepseek/deepseek-v4.1-flash,z-ai/glm-5.3-uncensored,z-ai/glm-5.3,qwen/qwen3.8-27b-uncensored,deepseek/deepseek-v4-pro,moonshotai/kimi-k2.6,qwen/qwen3.6-35b-a3b,google/gemma-4-31b-it"
OPENDESIGNGO_MODELS = "deepseek-v4.1-flash,deepseek-v4.1-flash-eco,deepseek-v4-pro,deepseek-v4-flash,claude-haiku-5.5,gpt-6-luna,glm-5.3-flash,kimi-k2.7-code,minimax-m3.1-flash,mimo-v2.6-flash,mimo-v2.6-pro"
# Ids from GET https://api.impact-relay.com/v1/models (2026-12-06).
# Chat model ids from GET https://api.atlara.ai/v1/models (2026-12-12); ids are case-sensitive.
ATLARA_MODELS = "DeepSeek-V4.1-Flash,GLM-5.3,qwen/qwen3.8-27b,claude-haiku-5.5,gpt-6-luna,sonnet-5.5,gpt-sol-6.2"
IMPACTRELAY_MODELS = "deepseek-v4.1-flash-free,qwen3.8-27b-free,gpt-6-luna,gpt-6.1-terra,claude-haiku-5-5,gemini-3.5-flash-lite,gemini-3.8-flash,grok-4.7,claude-sonnet-5-5,gpt-6.2-sol"
# TopxAI text models (https://api.topxai.xyz); all three take 1M context, 128K output.
TOPXAI_MODELS = "topx-pip,topx-arc,topx-orb"
# https://api.bf16.ai/v1/models
BF16_MODELS = "bf16/auto,bf16/auto:fast,bf16/auto:reasoning,bf16/deepseek-v4.1-flash-1017-exl3-2.5bpw"
# Ids from the public https://infer.flow7.org/api/public/catalog (2026-12-08), no key needed to list them.
INFER_MODELS = "infer/gpt-6.2-sol:low-cost,infer/gpt-6.1-terra:low-cost,infer/gpt-6.2-astra:low-cost,infer/claude-sonnet-5-5:low-cost,infer/claude-opus-5-5:low-cost,infer/grok-4.7:low-cost"
# Chat models from https://hips.com/api/models (2027-01-02); the first is the default.
HIPS_MODELS = "deepseek-v4.1-flash,deepseek-v4.1-flash-1017,deepseek-v4.1-flash-1214,deepseek-v4.1-flash-1214-uncensored,kimi-k3.1-pro,deepseek-v4-pro,deepseek-v4-pro-0813,gpt-oss-20b,glm-5.3,qwen3-30b-a3b-instruct-2507,qwen3.8-27b,gemma-4-31b-it,muse-glimmer-30b,gpt-oss-120b,claude-sonnet-5-5,ministral-3-8b-instruct-2512,devstral-small-2-24b-instruct-2512,claude-opus-5-5,nvidia-nemotron-3.5-lightning-30b-a3b,qwen3.6-40b-uncensor,qwen3.5-9b,gemma-4-e4b-it-8b,granite-4.2-8b,qwen3.6-35b-a3b,north-mini-code-1.0-30b,huihui-qwen3.8-27b-abliterated,ministral-3-14b-instruct-2512,nvidia-nemotron-3-nano-30b-a3b,gemini-nano-banana-3,mimo-v2.6-pro,glm-5.4,gemini-carbon-latest,gemini-neon-latest,gemini-helium,agent-venus-35ba3b-57b,deepseek-v4.1-flash-uncensored-fast,hy4.1-flash,qwen4-35b-a3b"
# Provider-pinned ids from GET https://api.hopscotchlabs.ai/v1/models (2026-12-17; listing needs a key); anthropic/claude-haiku-4-5-20251001 replaced by z-ai/glm-5.3-flash (deprecated 2026-10-15; Claude 5.5 ids reject the temperature this channel sends, checked 2026-12-22).
HOPSCOTCH_MODELS = "z-ai/glm-5.3,google-aistudio/gemini-4-neon,google-aistudio/gemini-3.8-flash,z-ai/glm-5.3-flash"
# Model ids from https://www.ruapi.ai/pricing?lng=en (2026-12-15).
RUAPI_MODELS = "deepseek-flash,claude-haiku-5-5,gpt-6-luna,gemini-3.8-flash,claude-sonnet-5-5,gpt-6.2-sol,deepseek-v4-pro,qwen4-max"
# Chat Completions model ids listed at https://airub.ru/models (gpt-5.4 is Responses-only, so it is left out).
AIRUB_MODELS = "gpt-5.4-mini,gpt-5.5,gpt-5.6-terra,gpt-5.6-sol,gpt-6-sol,gpt-6.2-sol,gpt-6.2-astra,claude-haiku-5-5,claude-sonnet-5-5,claude-opus-5-5,claude-fable-5-2,claude-sonnet-5,claude-opus-5,gemini-4-argon,grok-4.7"
WORLDROUTER_MODELS = "deepseek-v4-flash,gpt-5.4-mini,gpt-5.4,claude-sonnet-4-6,claude-fable-5,claude-fable-5-1,claude-haiku-4-5,claude-haiku-5-5,claude-opus-4-6,claude-opus-4-7,claude-opus-4-8,claude-opus-5,claude-opus-5-5,claude-sonnet-5,claude-sonnet-5-5,deepseek-v3.2,deepseek-v4-pro,deepseek-v4-1-flash,ernie-5.0,glm-4.5-air,glm-4.6,glm-4.7,glm-4.7-flash,glm-5,glm-5.1,glm-5.2,glm-5.3,glm-5.3-flash,gpt-5.4-nano,gpt-5.4-pro,gpt-5.5,gpt-5.6-luna,gpt-5.6-sol,gpt-5.6-terra,gpt-6-astra,gpt-6-luna,gpt-6-sol,gpt-6.1-sol,gpt-6.1-terra,kimi-k2.6,kimi-k2.7-code,kimi-k3,MiniMax-M2.5,MiniMax-M2.7,MiniMax-M2.7-highspeed,MiniMax-M3"
ATLASCLOUD_MODELS = "deepseek-ai/deepseek-v4-flash,zai-org/glm-5.3-flash,moonshotai/kimi-k2.6,qwen/qwen3.5-flash,minimaxai/minimax-m2.5"
CheaperInference_MODELS = "gpt-5.4-mini,gpt-5.4,claude-sonnet-5,gemini-3.1-pro,deepseek-v4-flash"
SILICONFLOW_MODELS = "tencent/Hy4-preview,zai-org/GLM-5.3,deepseek-ai/DeepSeek-V4-Flash,meituan-longcat/LongCat-2.0,zai-org/GLM-5.2,deepseek-ai/DeepSeek-V4-Pro,Qwen/Qwen3.8-27B"
AI302_MODELS = "deepseek-v4-pro,deepseek-v4-flash"
ZIJIEHUOSHAN_MODELS = "doubao-seed-evolving,doubao-seed-2-1-pro-260915,doubao-seed-2-1-turbo-260628,doubao-seed-character-260628,doubao-seed-2-0-pro-260215,doubao-seed-2-0-mini-260428"
MINIMAX_MODELS = "MiniMax-M3.1-Flash,MiniMax-M4,MiniMax-M3,MiniMax-M2.7,MiniMax-M2.7-highspeed"
XIAOMI_MODELS = 'mimo-v2.6-flash,mimo-v2.6-pro,mimo-v2.5-pro,mimo-v2.5'
INFISTAR_MODELS = "gpt-5.4-mini,deepseek-v4-flash,gpt-5.4,claude-sonnet-5,gemini-3.8-flash,qwen3.7-plus"

# ---------TTS 语音合成模型=====================================================
GEMINI_TTS_MODELS = "gemini-3.8-flash-tts"
BAILIAN_TTS_MODELS = 'qwen3-tts-flash,qwen3-tts-instruct-flash,qwen-tts-latest,qwen-tts'
OPENAITTS_TTS_MODELS = "tts-1,tts-1-hd,gpt-4o-mini-tts"
OPENROUTER_TTS_MODELS = "qwen/qwen-audio-3.0-tts-flash,qwen/qwen-audio-3.0-tts-plus,microsoft/mai-voice-2-flash,x-ai/grok-voice-tts-1.0,google/gemini-3.8-flash-tts,google/gemini-3.8-flash-lite-tts,deepgram/flux-tts,canopylabs/orpheus-3b-0.1-ft,hexgrad/kokoro-82m,mistralai/voxtral-mini-tts-2603,elevenlabs/eleven-v3,elevenlabs/eleven-multilingual-v2,elevenlabs/eleven-flash-v2.5,minimax/speech-2.8-hd,minimax/speech-2.8-turbo,bytedance-seed/seed-tts-3-0,deepgram/aura-2,microsoft/mai-voice-2.1,microsoft/mai-voice-2.1-flash,qwen/qwen-audio-3.1-tts-flash,speechify/simba-3.5"
# OpenRouter TTS models that only return wav/pcm audio (no mp3); request wav for these
OPENROUTER_TTS_WAV_MODELS = "google/gemini-3.8-flash-tts,google/gemini-3.8-flash-lite-tts"
SILICONFLOW_TTS_MODELS = "fnlp/MOSS-TTSD-v0.5,FunAudioLLM/CosyVoice2-0.5B"
MINIMAXI_TTS_MODELS = "speech-2.8-hd,speech-2.8-turbo,speech-2.6-hd,speech-2.6-turbo,speech-02-hd,speech-02-turbo"
ELEVENLABS_TTS_MODELS = "eleven_v4,eleven_v3,eleven_multilingual_v2"
XIAOMI_TTS_MODELS = 'mimo-v2.5-tts'
FISHAUDIO_TTS_MODELS = 's3-pro,s3-pro-free,s2.1-pro,s2-pro,s2.1-pro-free,drama-3'
ANIWAFFLE_TTS_MODELS = 'waffle:0.1-flash-preview,waffle:0.1-preview,waffle:0.1-stereo-preview'

# ------------默认TTS配音角色=================================
SILICONFLOW_ROLES = "alex,benjamin,charles,david,anna,bella,claire,diana"
CHATTTS_ROLES = "11,12,16,2222,4444,6653,7869,9999,5,13,14,1111,3333,4099,5099,5555,8888,6666,7777"
OPENAITTS_ROLES = "alloy,ash,ballad,coral,echo,fable,onyx,nova,sage,shimmer,verse"
XAITTS_ROLES = 'eve,ara,rex,sal,leo'
# GET https://api.lokutor.com/v1/audio/voices (2026-12-10): F1-F5 female, M1-M5 male
LOKUTOR_ROLES = 'F1,F2,F3,F4,F5,M1,M2,M3,M4,M5'
MITTS_ROLES = 'mimo_default,default_zh,冰糖,茉莉,苏打,白桦,Mia,Milo,Dean,Chloe,default_en'
GEMINITTS_ROLES = "Zephyr,Puck,Charon,Kore,Fenrir,Leda,Orus,Aoede,Callirrhoe,Autonoe,Enceladus,Iapetus,Umbriel,Algieba,Despina,Erinome,Algenib,Rasalgethi,Laomedeia,Achernar,Alnilam,Schedar,Gacrux,Pulcherrima,Achird,Zubenelgenubi,Vindemiatrix,Sadachbia,Sadaltager,Sulafat"

# ---------------- 中日韩 泰国语 高棉语 粤语 不使用空格
CJK_LANG = ["zh", "ja", "ko", "th", "km", "yue", "lo", "lao"]
# 常见标点
PUNC_FLAGS = [",", ".", "?", "!", ";", "，", "。", "？", "；", "！"]
# 逗号等软性标点
PUNC_FLAGS_HALF = [",", "，", "-", "、", ":", "："]
# 句子终止标点
PUNC_FLAGS_END = [".", "。", "?", "？", "!", "！"]
NON_WORD = r"""^[,.?!;'"_，。？；‘’“”！~@#￥%…&*（【】）｛｝《、》$()\[\]{}=+<>\s-]+$"""

# ------------跳过使用代理的域名---------------
# 不使用代理的域名
no_proxy = ",".join([
    # --- 腾讯云 ---
    "tencentcloudapi.com", ".tencentcloudapi.com",

    # --- HuggingFace ---
    "hf-mirror.com", ".hf-mirror.com",

    # --- 百度 (包含 fanyi.baidu 等所有子域) ---
    "baidu.com", ".baidu.com",

    # --- 字节跳动 (包含 openspeech 等所有子域) ---
    "bytedance.com", ".bytedance.com", ".volces.com", "volces.com",

    # --- MiniMax ---
    "api.minimaxi.com", ".minimaxi.com",

    # --- DeepSeek ---
    "api.deepseek.com", ".deepseek.com",

    # --- ModelScope ---
    "modelscope.cn", ".modelscope.cn",

    # --- 阿里云 (包含 dashscope, aliyuncs 等) ---
    "aliyuncs.com", ".aliyuncs.com",

    # --- SiliconFlow ---
    "siliconflow.cn", ".siliconflow.cn",

    "ms.show", ".ms.show",
    "bigmodel.cn", ".bigmodel.cn",

    "api.gradio.app", ".api.gradio.app",

    # --- 本地回环 (涵盖所有端口：7860, 8000, 9880, 5051等) ---
    "localhost",
    "127.0.0.1",
    "127.0.0.2",
    "0.0.0.0",
])

# -------------模型下载地址===========================================
# 统一上传到  huggingface.co ，方便中国大陆直接使用国内镜像站 hf-mirror.com, github.com 国内下载极慢，几KB/s,无权威镜像站
# crispasr windows cuda 内层无 文件夹 .zip
CRISPASR_URL_HF = '/mortimerme/repocollect/resolve/main/crispasr-win-cuda126.zip?download=true'
# windows vulkan .zip
CRISPASR_VULKAN_URL_HF = '/mortimerme/repocollect/resolve/main/crispasr-win-vulkan.zip?download=true'
# linux cuda gz
CRISPASR_LINUX_URL_HF = '/mortimerme/repocollect/resolve/main/crispasr-linux-vulkan.tar.gz?download=true'
CRISPASR_DARWIN_URL_HF = f'/mortimerme/repocollect/resolve/main/crispasr-macos-{"x86_64" if IS_MAC_INTEL else "arm64"}.tar.gz?download=true'

# 内置说话人下载地址
BUILTINT_URL_HF = [
    "/mortimerme/repocollect/resolve/main/onnx/seg_model.onnx?download=true",
    "/mortimerme/repocollect/resolve/main/onnx/nemo_en_titanet_small.onnx?download=true",
    "/mortimerme/repocollect/resolve/main/onnx/3dspeaker_speech_eres2net_large_sv_zh-cn_3dspeaker_16k.onnx?download=true"
]

#  nemotron-3-diarization 说话人分离模型下载
#  https://huggingface.co/audio-cpp/Nemotron-3-Diarization-GGUF/resolve/main/nemotron-3-diarization-q8_0.gguf?download=true
NEMOTRON_3_DIARIZATION_URL='/audio-cpp/Nemotron-3-Diarization-GGUF/resolve/main/nemotron-3-diarization-q8_0.gguf?download=true'

PUNC_TORCH_MODEL_URL='/mortimerme/repocollect/resolve/main/punc_ct-transformer_zh-cn-common-vocab272727-pytorch.zip?download=true'

# 内置标点恢复模型下载地址
PUNC_RESTORE_HF = [
    "/mortimerme/repocollect/resolve/main/puntc/model.onnx?download=true",
    "/mortimerme/repocollect/resolve/main/puntc/config.yaml?download=true",
    "/mortimerme/repocollect/resolve/main/puntc/tokens.json?download=true",
]
# 降噪模型下载地址
DENOISE_URL_HF = '/mortimerme/repocollect/resolve/main/onnx/{}?download=true'

# 背景音频分离地址前缀
UVR_URL_HF = '/mortimerme/repocollect/resolve/main/onnx/{}?download=true'
# M2M100模型下载地址
M2M100_URL_HF = '/mortimerme/repocollect/resolve/main/m2m100_12b_model.zip?download=true'
# ZipVoice-TTS 下载地址
ZIPVOICE_URL_HF = '/mortimerme/repocollect/resolve/main/zipvoice-tts.zip?download=true'
# VITS-TTS 下载地址
VITS_URL_HF = '/mortimerme/repocollect/resolve/main/vits-tts.zip?download=true'
# GPTW 用于 piper-TTS  下载地址
GPTW_URL_HF = '/mortimerme/repocollect/resolve/main/G2PWModel-v2-onnx.zip?download=true'
# 小红书语音识别 fireredasr 下载地址
FIRERED_URL_HF = '/mortimerme/repocollect/resolve/main/fireredasr2aed.zip?download=true'
# dolphine 语音识别模型下载地址
DOLPHIN_URL_HF = '/mortimerme/repocollect/resolve/main/dolphin.zip?download=true'
# omnilingual 语音识别模型下载地址
OMNILINGUAL_URL_HF = '/mortimerme/repocollect/resolve/main/omnilingual.zip?download=true'

# realtime stt
REALTIME_URL_HF = '/mortimerme/repocollect/resolve/main/realtimestt.zip?download=true'

# whisper.cpp 模型下载地址
CRISPASR_MODEL_URL_HF = '/ggerganov/whisper.cpp/resolve/main/{}?download=true'
CRISPASR_VAD="/cstr/silero-vad-GGUF/resolve/baa429e63d02402131ff3ed4369e9b40d4981627/ggml-silero-v6.3.0.bin?download=true"

# spacy_ontonotes.zip
SPACY_URL_HF = '/mortimerme/repocollect/resolve/main/spacy_ontonotes.zip?download=true'

# audio.cpp 无内层目录，直接解压到 root_dir/audio_cpp
# macos arm64 .tar.gz
AUDIO_CPP_MAC_HF = f"/mortimerme/repocollect/resolve/main/audio-bin-macos-{'x64-cpu' if IS_MAC_INTEL else 'arm64-metal'}.tar.gz?download=true"
# ubuntu x64 vulkan .tar.gz
AUDIO_CPP_LINUX_VULKAN_HF = "/mortimerme/repocollect/resolve/main/audio-bin-ubuntu-x64-vulkan-portable.tar.gz?download=true"
# win vulkan .zip
AUDIO_CPP_WIN_VULKAN_HF = "/mortimerme/repocollect/resolve/main/audio-bin-windows-x64-vulkan-portable.zip?download=true"
# win cuda12.4 .zip
AUDIO_CPP_WIN_HF = "/mortimerme/repocollect/resolve/main/audio-bin-windows-x64-cuda12.4.zip?download=true"

AUDIOCPP_VAD_URL="/mortimerme/repocollect/resolve/main/silero_vad_16k.safetensors?download=true"
AUDIO_CPP_MELBAND = "/audio-cpp/audio.cpp-gguf/resolve/main/Mel-Band-RoFormer-GGUF/mel-band-roformer-q8_0.gguf?download=true"
AUDIO_CPP_BS = "/audio-cpp/audio.cpp-gguf/resolve/main/BS-RoFormer-ep368-GGUF/bs-roformer-ep368-q8_0.gguf?download=true"
ZIPENHANCER_HF = "/mortimerme/repocollect/resolve/main/zipenhancer.safetensors?download=true"


# llama  无内层目录，直接解压到 llama_cpp
# llama mac arm64 .gz
LLAMA_MAC_ARM = "/mortimerme/repocollect/resolve/main/llama-bin-macos-arm64.tar.gz?download=true"
# ubuntu x64 vulkan .gz
LLAMA_LINUX_VULKAN = "/mortimerme/repocollect/resolve/main/llama-bin-ubuntu-vulkan.tar.gz?download=true"
# win cuda12.4 .zip
LLAMA_WIN_CUDA = "/mortimerme/repocollect/resolve/main/llama-bin-win-cuda.zip?download=true"
# win vulkan .zip
LLAMA_WIN_VULKAN = "/mortimerme/repocollect/resolve/main/llama-bin-win-vulkan.zip?download=true"
LLAMA_MODEL_MAP = {
    "Hy-MT2-1.8B": {
        "url": "/tencent/Hy-MT2-1.8B-GGUF/resolve/main/Hy-MT2-1.8B-Q8_0.gguf?download=true",
        "file": "tencent/Hy-MT2-1.8B-Q8_0.gguf"
    },
    "Hy-MT2-7B": {
        "url": "/tencent/Hy-MT2-7B-GGUF/resolve/main/HY-MT2-7B-Q8_0.gguf?download=true",
        "file": "tencent/HY-MT2-7B-Q8_0.gguf"
    },
    "Hy-MT3-1.8B":{
        "url":"/tencent/Hy-MT3-1.8B-GGUF/resolve/main/Hy-MT3-1.8B-Q8_0.gguf?download=true",
        "file":"tencent/Hy-MT3-1.8B-Q8_0.gguf"
    },
    "Hy-MT3-7B":{
        "url":"/tencent/Hy-MT3-7B-GGUF/resolve/main/Hy-MT3-7B-Q8_0.gguf?download=true",
        "file":"tencent/Hy-MT3-7B-Q8_0.gguf"
    },
    "Hy-MT3-30B-A3B":{
        "url":"/tencent/Hy-MT3-30B-A3B-GGUF/resolve/main/Hy-MT3-30B-A3B-Q8_0.gguf?download=true",
        "file":"tencent/Hy-MT3-30B-A3B-Q8_0.gguf"
    },
    "Index-Translate-9B":{
        "url":"/IndexTeam/Index-Translate-9B-GGUF/resolve/main/Index-Translate-9B.Q8_0.gguf?download=true",
        "file":"indexteam/Index-Translate-9B.Q8_0.gguf"
    }
}

RUBBERBAN_WIN="/mortimerme/repocollect/resolve/main/rubberband-win.zip?download=true"

# 人声背景声分离模型
SOURCE_SPEARATE_MODELS=[
            'spleeter',
            'mel_band_roformer',
            'bs_roformer',
            'UVR-MDX-NET-Inst_HQ_4',
            'UVR-MDX-NET-Inst_HQ_1',
            'UVR-MDX-NET-Inst_HQ_2',
            'UVR-MDX-NET-Inst_HQ_3',
            'UVR-MDX-NET-Inst_HQ_5',
            'UVR-MDX-NET-Inst_Main',
            'UVR-MDX-NET-Inst_1',
            'UVR-MDX-NET-Inst_2',
            'UVR-MDX-NET-Inst_3'
        ]
# 降噪模型
NOISE_MODELS=["dpdfnet2.onnx","dpdfnet4.onnx","dpdfnet8.onnx","zipenhancer"]
# 说话人分离模型
SPEAKER_MODELS=['built','nemotron-3-diarization', 'ali_CAM', 'pyannote']
# ----------Rubberband 库安装提示------------------
INSTALL_RUBBERBAND_TIPS = """Windows: For Windows systems, please download the file, extract it, and place it in the ffmpeg folder in the current directory. Use a better audio acceleration algorithm\nhttps://breakfastquay.com/files/releases/rubberband-4.0.0-gpl-executable-windows.zip
Darwin: `brew install rubberband`  and  `uv add pyrubberband` Use a better audio acceleration algorithm
Linux: `sudo apt install rubberband-cli libsndfile1-dev` and `uv add pyrubberband`  Use a better audio acceleration algorithm"""


# ass 硬字幕样式
DEFAULT_STYLE = {
    'Name': 'Default',
    'Fontname': 'Arial',
    'Bottom_Fontname': 'Arial',
    'Fontsize': 16,
    'Bottom_Fontsize': 16,
    'PrimaryColour': '&H00FFFFFF&',
    'Bottom_PrimaryColour': '&H00FFFFFF&',
    'SecondaryColour': '&H00FFFFFF&',
    'OutlineColour': '&H00000000&',
    'BackColour': '&H00000000&',
    'Bold': 0,
    'Italic': 0,
    'Bottom_SecondaryColour': '&H00FFFFFF&',
    'Bottom_OutlineColour': '&H00000000&',
    'Bottom_BackColour': '&H00000000&',
    'Bottom_Bold': 0,
    'Bottom_Italic': 0,
    'Underline': 0,
    'StrikeOut': 0,
    'ScaleX': 100,
    'ScaleY': 100,
    'Spacing': 0,
    'Angle': 0,
    'BorderStyle': 1,
    'Outline': 0.5,
    'Shadow': 0.5,
    'Alignment': 2,
    'MarginL': 10,
    'MarginR': 10,
    'MarginV': 10,
    'Encoding': 1
}

# --------进度状态提示文字-----------------------
END_STATUS = "end"
ERROR_STATUS = "error"
SUCCEED_STATUS = "succeed"
STOP_STATUS = "stop"
ING_STATUS = "ing"
