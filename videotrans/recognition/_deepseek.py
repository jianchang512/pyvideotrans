import logging,time
from dataclasses import dataclass
from pathlib import Path
from typing import List,  Union

import requests
from requests.exceptions import SSLError
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_not_exception_type, before_log, after_log
from urllib3.exceptions import MaxRetryError

from videotrans.configure.config import params,settings,logger
from videotrans.configure.excepts import NO_RETRY_EXCEPT, SpeechToTextError
from videotrans.recognition._base import BaseRecogn
from videotrans.task.taskcfg import SrtItem



@dataclass(repr=False)
class DeepSeekASR(BaseRecogn):
    def __post_init__(self):
        super().__post_init__()
        self.api_key = params.get('deepseek_key')
        self.model_name=""

    def _exec(self) -> Union[List[SrtItem], None]:
        if self._exit(): return
        self.signal(text=f"start speech to srt")
        raws = self.cut_audio()
        err='unknown error'
        ok_nums=0
        url = "https://api.deepseek.com/v1/tools/asr"
        headers = {"Authorization": f"Bearer {self.api_key}",'Accept': 'application/json',}
        for i, it in enumerate(raws):
            try:
                with open(it['filename'], "rb") as audio_file:
                    response = requests.post(url, headers=headers, files={ "file": (Path(it['filename']).name, audio_file)}, verify=settings.get("verify_ssl",False))
                    # 有望恢复的，继续下一个识别
                    if response and response.status_code in [503,504]:
                        err=f'{response.status_code=}: Recognition timed out or server busy\nduration={it["end_time"]-it["start_time"]}ms'
                        time.sleep(self.asr_wait or 1)
                        continue
                    response.raise_for_status()
                    raws[i]['text'] = response.json()['text']
                    self.signal(text=f"{raws[i]['text']}\n", type='subtitle')
                    ok_nums+=1
                    if self.asr_wait>0:
                        time.sleep(self.asr_wait)
            except (SSLError,MaxRetryError):
                raise SpeechToTextError("Please verify that the API key is correct")
            except Exception:
                raise

        if ok_nums<1:
            raise SpeechToTextError(err)
        return raws


