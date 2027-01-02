# -*- coding: utf-8 -*-
import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict

from videotrans.configure._paths import ROOT_DIR
from videotrans.configure._logging import _write_with_retry
from videotrans.configure.constants import (
    CHATTTS_ROLES,
    BF16_MODELS,
    OPENAIRECOGNAPI_MODELS,
     MINIMAX_MODELS,
    XIAOMI_MODELS,  AI302_MODELS, BAILIAN_MODELS, CHATGPT_MODELS, AZURE_MODELS, LOCALLLM_MODELS,
    ZHIPUAI_MODELS, DEEPSEEK_MODELS, OPENROUTER_MODELS, WORLDROUTER_MODELS, LITELLM_MODELS, APIROUTE_MODELS, CheaperInference_MODELS,
    SILICONFLOW_MODELS, ZIJIEHUOSHAN_MODELS, GEMINI_MODELS, OPENAITTS_TTS_MODELS, INFISTAR_MODELS, ATLASCLOUD_MODELS, OPPER_MODELS, RUNCRATE_MODELS

)

RENAMED_TTS_SETTING_KEYS = {
    "openaitts_model": "openaitts_tts_model",
}


@dataclass
class AppSettings:
    """
    AppSettings: 对应 cfg.json，包含 parse_init 功能
    """
    lang: str = ""
    hf_token: str = ""
    proxy: str = ''

    _json_path: str = f"{ROOT_DIR}/videotrans/cfg.json"



    def __post_init__(self):
        self.parse_init()

    def save(self, data: Dict = None):
        if data:
            return self.parse_init(data)
        self._save_to_disk()

    def parse_init(self, update_data: Dict = None) -> Dict:

        if update_data:
            self._apply_dict(update_data)
            self._save_to_disk()
            return self.to_dict()

        default = self._get_defaults()
        if not Path(self._json_path).exists():
            self._apply_dict(default)
            self._save_to_disk()
            return default

        try:
            temp_json = json.loads(Path(self._json_path).read_text(encoding='utf-8',errors="ignore"))
        except json.JSONDecodeError:
            self._apply_dict(default)
            return default
        # cfg.json 必须是键值对象，其他合法 JSON 类型按空配置处理
        if not isinstance(temp_json, dict):
            self._apply_dict(default)
            return default

        # 迁移旧版 TTS 模型列表参数名，同时保留用户已保存的新参数
        for old_key, new_key in RENAMED_TTS_SETTING_KEYS.items():
            if old_key in temp_json:
                old_value = temp_json.pop(old_key)
                if new_key not in temp_json:
                    temp_json[new_key] = old_value
                else:
                    new_models = str(temp_json[new_key]).split(',')
                    old_models = str(old_value).split(',')
                    for model in old_models:
                        if model not in new_models:
                            new_models.append(model)
                    temp_json[new_key] = ",".join(new_models)

        merged_settings = {}

        for py_key, val in temp_json.items():
            value = str(val).strip()
            # hotwords 为自由文本，不按数字或布尔值转换
            if py_key == 'hotwords':
                merged_settings[py_key] = value
            elif re.match(r'^\d+$', value):
                merged_settings[py_key] = int(value)
            elif re.match(r'^\d*\.\d+$', value):
                merged_settings[py_key] = float(value)
            elif value.lower() == 'true':
                merged_settings[py_key] = True
            elif value.lower() == 'false':
                merged_settings[py_key] = False
            else:
                merged_settings[py_key] = value

        _extend_models = list(self._models_dict().keys())

        for m in _extend_models:
            def_val = str(default.get(m, ''))
            curr_val = str(merged_settings.get(m, def_val))

            _de = def_val.split(',')
            _cache = curr_val.split(',')
            _new = [str(it) for it in _cache if it and it not in _de]
            if _new:
                _de.extend(_new)
            merged_settings[m] = ",".join(_de)

        default.update(merged_settings)

        self._apply_dict(default)
        self._save_to_disk()
        self._handle_hf_token()

        return self.to_dict()

    @staticmethod
    def _models_dict():
        from videotrans.configure.constants import CLOUDGPU_MODELS, STANDARDCOMPUTE_MODELS, UBERLLM_MODELS, REQUESTY_MODELS, TRUSTEDROUTER_MODELS, OPENLLM_MODELS, AIGROW_MODELS, TEAMOROUTER_MODELS, ONOMEO_MODELS, ATMOROUTER_MODELS, LLMTR_MODELS, STRAITLY_MODELS, MORSE_MODELS, OPENDESIGNGO_MODELS, IMPACTRELAY_MODELS, TOPXAI_MODELS, INFER_MODELS, HOPSCOTCH_MODELS, RUAPI_MODELS, AIRUB_MODELS, ATLARA_MODELS, QUICKSILVERPRO_MODELS
        # 存储用于在设置界面手动填写的、用于供选择当前使用的n个模型，一般用于文本生成模型
        return {
            "ai302_model": AI302_MODELS,
            "api_route_model": APIROUTE_MODELS,
            "atlascloud_model": ATLASCLOUD_MODELS,
            "azure_model": AZURE_MODELS,
            'bailian_model': BAILIAN_MODELS,
            "bf16_model": BF16_MODELS,
            "chatgpt_model": CHATGPT_MODELS,
            "chattts_voice": CHATTTS_ROLES,
            "cheaperinference_model": CheaperInference_MODELS,
            "deepseek_model": DEEPSEEK_MODELS,
            "gemini_model": GEMINI_MODELS,
            "infistar_model": INFISTAR_MODELS,
            "litellm_model": LITELLM_MODELS,
            "localllm_model": LOCALLLM_MODELS,
            "minimaxi_model": MINIMAX_MODELS,
            "openairecognapi_model": OPENAIRECOGNAPI_MODELS,
            "openaitts_tts_model": OPENAITTS_TTS_MODELS,
            "openrouter_model": OPENROUTER_MODELS,
            "opper_model": OPPER_MODELS,
            "runcrate_model": RUNCRATE_MODELS,
            "cloudgpu_model": CLOUDGPU_MODELS,
            "siliconflow_model": SILICONFLOW_MODELS,
            "standardcompute_model": STANDARDCOMPUTE_MODELS,
            "uberllm_model": UBERLLM_MODELS,
            "requesty_model": REQUESTY_MODELS,
            "trustedrouter_model": TRUSTEDROUTER_MODELS,
            "openllm_model": OPENLLM_MODELS,
            "aigrow_model": AIGROW_MODELS,
            "teamorouter_model": TEAMOROUTER_MODELS,
            "onomeo_model": ONOMEO_MODELS,
            "atmorouter_model": ATMOROUTER_MODELS,
            "llmtr_model": LLMTR_MODELS,
            "straitly_model": STRAITLY_MODELS,
            "morse_model": MORSE_MODELS,
            "opendesigngo_model": OPENDESIGNGO_MODELS,
            "impactrelay_model": IMPACTRELAY_MODELS,
            "topxai_model": TOPXAI_MODELS,
            "infer_model": INFER_MODELS,
            "hopscotch_model": HOPSCOTCH_MODELS,
            "ruapi_model": RUAPI_MODELS,
            "airub_model": AIRUB_MODELS,
            "atlara_model": ATLARA_MODELS,
            "quicksilverpro_model": QUICKSILVERPRO_MODELS,
            "worldrouter_model": WORLDROUTER_MODELS,
            "xiaomi_model": XIAOMI_MODELS,
            "zhipuai_model": ZHIPUAI_MODELS,
            "zijiehuoshan_model": ZIJIEHUOSHAN_MODELS,
        }

    def _get_defaults(self) -> Dict:
        _d = {
            "lang": "",
            "Faster_Whisper_XXL": "",
            "crf": 23,
            "fps_mode": "vfr",
            "hotwords": "",
            "edgetts_max_concurrent_tasks": 10,
            "edgetts_retry_nums": 3,
            "del_end_punc": True,
            "force_lib": False,
            "hw_decode": False,
            "preset": "slow",
            "ffmpeg_cmd": "",
            "aisendsrt": True,
            "dont_notify": False,
            "video_codec": 264,
            "out_video_ext": ".mp4",
            "noise_separate_nums": 4,
            "aitrans_temperature": 0.1,
            "batch_nums": 0,


            "verify_ssl":False,

            "max_audio_speed_rate": 50,
            "max_video_pts_rate": 10,
            "max_video_speedup_rate": 10,

            "threshold": 0.45,
            "no_speech_threshold": 0.6,
            "min_speech_duration_ms": 3000,
            "max_speech_duration_s": 5,
            "min_silence_duration_ms": 600,

            "max_speech_duration_s2": 1.0,
            "min_speech_duration_ms2": 300,
            "model_for_recogn2":"large-v3-turbo",

            "vad_type": "silero",

            "trans_thread": 5,
            "aitrans_thread": 20,
            "translation_wait": 0.1,
            "dubbing_wait": 1,
            "dubbing_thread": 1,
            "asr_wait": 1,
            "normal_text": False,
            "remove_dubb_silence": True,
            "remove_dubb_all_silence": False,
            "remove_dubb_silence_level": 'default',
            "dubbing_normalize":False,
            "save_segment_audio": False,
            "countdown_sec": 30,
            "backaudio_volume": 0.8,
            "loop_backaudio": 1,

            "cuda_com_type": "default",
            "beam_size": 5,
            "best_of": 5,
            "condition_on_previous_text": False,
            "temperature": "0.0",
            "repetition_penalty": 1.0,
            "compression_ratio_threshold": 2.4,

            "show_more_settings": False,

            "hf_token": "",
            "cjk_len": 15,
            "other_len": 40,
            "llm_chunk_size": 40,
            "llm_ai_type": 1,
            "llm_resegment":False,
            "ultimate_mini":False,
            "gemini_recogn_chunk": 40,
            "zh_hant_s": True,
            "process_max": 0,
            "process_max_gpu": 1,
            "device_name":"auto",
            "retry_nums": 2,
            "proxy": ""
         }
        _d.update(self._models_dict())
        return _d

    def _apply_dict(self, data: Dict):
        for k, v in data.items():
            attr_name = k
            setattr(self, attr_name, v)

    def to_dict(self) -> Dict:
        data = {k: v for k, v in self.__dict__.items() if not k.startswith('_')}
        return data

    def _save_to_disk(self):
        try:
            _write_with_retry(self._json_path, json.dumps(self.to_dict(), ensure_ascii=False))
        except Exception as e:
            logging.getLogger('VideoTrans').exception(f'保存settings到本地失败：{e}', exc_info=True)

    def _handle_hf_token(self):
        p = Path(ROOT_DIR + "/models/hf_token.txt")
        if p.is_file():
            tk = p.read_text().strip()
            if tk:
                self.hf_token = tk
        if not p.is_file() and self.hf_token:
            p.write_text(self.hf_token)

    def __getitem__(self, key):
        attr = key
        return getattr(self, attr)

    def __setitem__(self, key, value):
        attr = key
        setattr(self, attr, value)

    def get(self, key, default=None):
        float_type = [
            "aitrans_temperature",
            "threshold",
            "no_speech_threshold",
            "backaudio_volume",
            "repetition_penalty",
            "compression_ratio_threshold",
            "translation_wait",
            "dubbing_wait",
            "max_audio_speed_rate",
            "max_video_pts_rate",
            "max_video_speedup_rate",
        ]
        int_type = [
            "crf",
            "edgetts_max_concurrent_tasks",
            "edgetts_retry_nums",
            "video_codec",
            "noise_separate_nums",
            "batch_nums",
            "min_speech_duration_ms",
            "max_speech_duration_s",
            "min_silence_duration_ms",
            "trans_thread",
            "aitrans_thread",
            "dubbing_thread",
            "countdown_sec",
            "loop_backaudio",
            "beam_size",
            "best_of",
            "cjk_len",
            "other_len",
            "llm_chunk_size",
            "gemini_recogn_chunk",
            "process_max",
            "process_max_gpu",
            "llm_ai_type",
            "retry_nums",
        ]
        try:
            if key in int_type:
                try:
                    return int(self[key])
                except (ValueError, TypeError, IndexError):
                    default = self._get_defaults()
                    return int(default[key])
            elif key in float_type:
                try:
                    return float(self[key])
                except (ValueError, TypeError, IndexError):
                    default = self._get_defaults()
                    return float(default[key])

            vl = self[key]

            if vl is False or key.lower() == 'false':
                return False
            if vl is True or key.lower() == 'true':
                return True
            return str(self[key])
        except (AttributeError, ValueError, IndexError, TypeError):
            return default
