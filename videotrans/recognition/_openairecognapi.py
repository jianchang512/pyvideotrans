import logging
import os
import re
import time
from dataclasses import dataclass
from typing import List,  Union
from tenacity import before_log, retry_if_not_exception_type, wait_fixed, stop_after_attempt, after_log, retry

import httpx
from openai import OpenAI,APIError
from videotrans.configure.config import params, logger, tr, settings
from videotrans.configure.excepts import SpeechToTextError, NO_RETRY_EXCEPT
from videotrans.recognition._base import BaseRecogn
from videotrans.task.taskcfg import SrtItem
# OpenAI 于 2027-02-26 停用这些模型（含带日期的快照，如 gpt-4o-mini-transcribe-2025-12-15），替代模型为 gpt-transcribe
_RETIRED_MODELS = ("whisper-1", "gpt-4o-transcribe", "gpt-4o-mini-transcribe", "gpt-4o-transcribe-diarize")
_SNAPSHOT_SUFFIX = re.compile(r"-\d{4}-\d{2}-\d{2}$")
def _extra_kwargs(detect_language):
    keys={}
    if detect_language and detect_language.lower() != 'auto':
        keys['languages']=[detect_language.split('-')[0]]
    hotwords=settings.get('hotwords')
    if hotwords.strip():
        keys["keywords"]=re.split(r',|，|\s+?',hotwords)
    return keys


@dataclass(repr=False)
class OpenaiAPIRecogn(BaseRecogn):

    def __post_init__(self):
        super().__post_init__()
        self.api_url = params.get('openairecognapi_api', '')
        # 2027 年 2 月 26 日 后，openai不再支持 whisper-1,gpt-4o-transcribe,gpt-4o-mini-transcribe,gpt-4o-transcribe-diarize 以及时间戳功能，统一改为预先vad后分段转录为纯文本
        if _SNAPSHOT_SUFFIX.sub("", self.model_name or "") in _RETIRED_MODELS:
            self.model_name="gpt-transcribe"
    @retry(retry=retry_if_not_exception_type(NO_RETRY_EXCEPT), stop=(stop_after_attempt(settings.get('retry_nums'))), wait=wait_fixed(5), before=before_log(logger, logging.INFO),after=after_log(logger, logging.INFO))
    def _exec(self) -> Union[List[SrtItem], None]:
        if self._exit(): return
        # 发送请求
        try:
            raws = self.cut_audio()
            client = OpenAI(
                api_key=params.get('openairecognapi_key', ''),
                base_url=self.api_url,
                http_client=httpx.Client(proxy=self.proxy_str or None)
            )
            for i, it in enumerate(raws):
                with open(it['filename'], 'rb') as file:
                    transcript = client.audio.transcriptions.create(
                        file=(os.path.basename(it['filename']), file.read()),
                        model=self.model_name,
                        prompt=params.get('openairecognapi_prompt', ''),
                        extra_body=_extra_kwargs(self.detect_language),
                        response_format="json"
                    )
                    if not hasattr(transcript, 'text') or not transcript.text or not transcript.text.strip():
                        continue
                    raws[i]['text'] = transcript.text
                if self.asr_wait>0:
                    time.sleep(self.asr_wait)
            return raws
        except APIError as e:
            raise SpeechToTextError(e.message)

