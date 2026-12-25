import logging,time
from dataclasses import dataclass
from typing import List,  Union

import requests
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_not_exception_type, before_log, after_log
from videotrans.configure.config import params,settings,logger
from videotrans.configure.constants import OPENROUTER_APP_HEADERS, OPENROUTER_ASR_WORD_TIMESTAMP_MODELS
from videotrans.configure.excepts import NO_RETRY_EXCEPT, SpeechToTextError
from videotrans.process._stt_utils import resegment, resegment_for_clone
from videotrans.recognition._base import BaseRecogn
from videotrans.task.taskcfg import SrtItem

# cut_audio() pads every clip with this much silence before the speech
CLIP_LEAD_SILENCE_S = 0.4
# verbose_json may name the language instead of giving its ISO code
_LANGUAGE_NAMES = {'chinese': 'zh', 'mandarin': 'zh', 'cantonese': 'yue', 'japanese': 'ja',
                   'korean': 'ko', 'thai': 'th', 'khmer': 'km', 'english': 'en'}


def _language_code(value) -> str:
    value = str(value or '').strip().lower()
    if not value:
        return ''
    return _LANGUAGE_NAMES.get(value, value.split('-')[0] if len(value.split('-')[0]) <= 3 else '')


@dataclass(repr=False)
class OpenRouterASR(BaseRecogn):
    def __post_init__(self):
        super().__post_init__()
        self.api_key = params.get('openrouter_key')

    @retry(retry=retry_if_not_exception_type(NO_RETRY_EXCEPT), stop=(stop_after_attempt(settings.get('retry_nums'))), wait=wait_fixed(2), before=before_log(logger, logging.INFO),  after=after_log(logger, logging.INFO))
    def _exec(self) -> Union[List[SrtItem], None]:
        if self._exit(): return
        self.signal(text=f"start speech to srt {self.model_name}")
        raws = self.cut_audio()
        # Models whose catalog entry supports word timestamps are re-segmented on word timing
        word_timestamps = self.model_name in OPENROUTER_ASR_WORD_TIMESTAMP_MODELS.split(',')
        segments = []
        language = ''
        err=''
        ok_nums=0
        for i, it in enumerate(raws):
            res_json=self._req(it['filename'], word_timestamps=word_timestamps)
            if word_timestamps and "error" in res_json:
                # An endpoint that cannot return timestamps rejects verbose_json; transcribe this clip as plain text
                res_json = self._req(it['filename'])
            if "error" in res_json:
                err=res_json['error']['message']
                continue
            raws[i]['text'] = res_json['text']
            self.signal(text=f"{res_json['text']}\n", type='subtitle')
            ok_nums+=1
            if word_timestamps:
                language = language or _language_code(res_json.get('language'))
                segments.append(self._clip_words(it, res_json))
            if self.asr_wait>0:
                time.sleep(self.asr_wait)
        if ok_nums<1:
            raise SpeechToTextError(err+f'\n{self.model_name=}')
        if not any(seg['words'] for seg in segments):
            return raws
        if self.detect_language and self.detect_language != 'auto':
            language = self.detect_language.split('-')[0]
        min_speech = max(int(float(settings.get('min_speech_duration_ms', 1000))), 200)
        max_speech = min(int(float(settings.get('max_speech_duration_s', 6)) * 1000), 25000)
        if max_speech <= min_speech:
            max_speech = min_speech + 1000
        reseg_fun = resegment_for_clone if self.is_for_clone else resegment
        return reseg_fun(segments, language or 'en', max_speech, min_speech, logs_file=None)

    @staticmethod
    def _clip_words(clip, res_json) -> dict:
        # Word times are relative to the padded clip; move them onto the source timeline inside the clip
        clip_start = clip['start_time'] / 1000
        clip_end = clip['end_time'] / 1000
        words = []
        for w in res_json.get('words') or []:
            text = str(w.get('word') or w.get('text') or '')
            if not text.strip() or w.get('start') is None:
                continue
            start = min(max(clip_start + float(w['start']) - CLIP_LEAD_SILENCE_S, clip_start), clip_end)
            end = float(w['end']) if w.get('end') is not None else float(w['start'])
            end = min(max(clip_start + end - CLIP_LEAD_SILENCE_S, start), clip_end)
            words.append({'word': text, 'start': start, 'end': end})
        # Without words, the clip text keeps the clip's own timing
        return {'text': res_json.get('text') or '', 'start': clip_start, 'end': clip_end, 'words': words}


    def _req(self,file,word_timestamps=False):
        url = "https://openrouter.ai/api/v1/audio/transcriptions"
        payload = {
            "input_audio": {
                "data": self._audio_to_base64(file),
                "format": "wav"
            },
            "model": self.model_name
        }
        if self.detect_language and self.detect_language!='auto':
            payload["language"]=self.detect_language.split('-')[0]
        if word_timestamps:
            payload["response_format"]="verbose_json"
            payload["timestamp_granularities"]=["word"]
        headers = {"Authorization": f"Bearer {self.api_key}","Content-Type": "application/json",**OPENROUTER_APP_HEADERS}
        try:
            response = requests.post(url, json=payload, headers=headers,verify=settings.get("verify_ssl",False))
            return response.json()
        except Exception as e:
            return {"error":{"message":str(e)}}


