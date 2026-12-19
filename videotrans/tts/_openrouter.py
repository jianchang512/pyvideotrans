
import logging
from typing import Union, Dict, List
import requests
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_not_exception_type, before_log, after_log
from videotrans.configure.config import settings, params,  logger
from videotrans.configure.constants import OPENROUTER_APP_HEADERS, OPENROUTER_TTS_WAV_MODELS
from videotrans.configure.excepts import NO_RETRY_EXCEPT
from videotrans.tts._base import BaseTTS

from dataclasses import dataclass

from videotrans.util.help_misc import vail_file



@dataclass(repr=False)
class OpenrouterTTS(BaseTTS):

    def __post_init__(self):
        super().__post_init__()
        self.model_name = params.get('openrouter_tts_model')
        self.speed=self.get_speed()

    @retry(retry=retry_if_not_exception_type(NO_RETRY_EXCEPT), stop=(stop_after_attempt(settings.get('retry_nums'))), wait=wait_fixed(2), before=before_log(logger, logging.INFO), after=after_log(logger, logging.INFO))
    def _run(self, data_item: Union[Dict, List, None], idx: int = -1) -> Union[str, None]:
        if vail_file(data_item['filename']):return
        url = "https://openrouter.ai/api/v1/audio/speech"
        # Gemini TTS 在 OpenRouter 上只返回 wav/pcm，不支持 mp3
        audio_format = "wav" if self.model_name in OPENROUTER_TTS_WAV_MODELS.split(',') else "mp3"
        payload = {
            "input": data_item['text'],
            "model": self.model_name,
            "response_format": audio_format,
            "speed": self.speed,
            "voice": data_item['role']
        }
        headers = {
            "Authorization": f"Bearer {params.get('openrouter_key')}",
            "Content-Type": "application/json",
            **OPENROUTER_APP_HEADERS
        }

        response = requests.post(url, json=payload, headers=headers,verify=settings.get("verify_ssl",False))
        response.raise_for_status()
        with open(data_item['filename'] + "." + audio_format, 'wb') as f:
            f.write(response.content)
        self.convert_to_wav(data_item['filename'] + "." + audio_format, data_item['filename'])

