import logging,time
from dataclasses import dataclass
from pathlib import Path
from typing import List,  Union

import requests
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_not_exception_type, before_log, after_log
from videotrans.configure.config import params,settings,logger
from videotrans.configure.excepts import NO_RETRY_EXCEPT, SpeechToTextError
from videotrans.recognition._base import BaseRecogn
from videotrans.task.taskcfg import SrtItem


@dataclass(repr=False)
class AI302Recogn(BaseRecogn):

    @retry(retry=retry_if_not_exception_type(NO_RETRY_EXCEPT), stop=(stop_after_attempt(settings.get('retry_nums'))), wait=wait_fixed(2), before=before_log(logger, logging.INFO),  after=after_log(logger, logging.INFO))
    def _exec(self) -> Union[List[SrtItem], None]:
        if self._exit(): return
        self.signal(text=f"start speech to srt")
        raws = self.cut_audio()
        apikey = params.get('ai302_key')
        langcode = self.detect_language.split('-')[0].lower()
        url = "https://api.302.ai/v1/audio/transcriptions"
        headers = {
            'Accept': 'application/json',
            'Authorization': f'Bearer {apikey}',
        }
        prompt = settings.get(f'initial_prompt_{self.detect_language.replace("-","_")}')
        err=''
        ok_nums=0
        for i, it in enumerate(raws):
            with open(it['filename'], 'rb') as f:
                audio_chunk = f.read()
            response = requests.post(url,
                 files={"file": (Path(it['filename']).name, audio_chunk)},
                 data={
                     "model": self.model_name,
                     'response_format': 'json',
                     'prompt': prompt,
                     'language': langcode},
                headers=headers)
                
            response.raise_for_status()
            res_json=response.json()
            if "text" not in res_json or "error" in res_json:
                err=f'{res_json}'
                continue
            raws[i]['text'] = res_json['text']
            ok_nums+=1
            if self.asr_wait>0:
                time.sleep(self.asr_wait)
        if ok_nums<1:
            raise SpeechToTextError(err)
        return raws
