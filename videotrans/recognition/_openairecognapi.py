# zh_recogn 识别
import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List,  Union

import httpx
from openai import OpenAI,APIConnectionError,APIError
from videotrans.configure.config import params,  logger,tr
from videotrans.configure import config
from videotrans.configure.excepts import SpeechToTextError, StopTask
from videotrans.recognition._base import BaseRecogn
from videotrans.task.taskcfg import SrtItem
from videotrans.util._ffmpeg_runner import runffmpeg
from videotrans.util._srt_parse import ms_to_time_string


def _verbose_json_model(name: str) -> bool:
    # OpenAI's reference: gpt-4o(-mini)-transcribe accept only json, and segment timestamps need
    # verbose_json. whisper-1 is the one model known to return them; others use the chunked json path.
    return (name or '').strip().lower() == 'whisper-1'


def _language_kwargs(detect_language):
    if detect_language and detect_language.lower() != 'auto':
        return {'language': detect_language.split('-')[0]}
    return {}


@dataclass(repr=False)
class OpenaiAPIRecogn(BaseRecogn):

    def __post_init__(self):
        super().__post_init__()
        self.api_url = params.get('openairecognapi_api', '')


    def _exec(self) -> Union[List[SrtItem], None]:
        if self._exit(): return
        # 如果是 gpt-4o-transcribe-diarize 说话人识别默认
        try:
            if self.model_name.lower() == 'gpt-4o-transcribe-diarize':
                return self._diarize()
            
            # 如果是第三方
            if not re.search(r'api\.openai\.com/v1', self.api_url):
                return self._thrid_api()

            if not _verbose_json_model(self.model_name):
                return self._thrid_api()

            mp3_tmp = config.TEMP_DIR + f'/recogn{time.time()}.mp3'
            runffmpeg([
                "-y",
                "-i",
                Path(self.audio_file).as_posix(),
                "-ac",
                "1",
                "-ar",
                "16000",
                mp3_tmp
            ])

            self.audio_file = mp3_tmp
            if not Path(self.audio_file).is_file():
                raise SpeechToTextError(f'No {self.audio_file}')
            # 发送请求
            raws = []
            client = OpenAI(api_key=params.get('openairecognapi_key', ''), base_url=self.api_url,
                            http_client=httpx.Client(proxy=self.proxy_str))
            with open(self.audio_file, 'rb') as file:
                transcript = client.audio.transcriptions.create(
                    file=(os.path.basename(self.audio_file), file.read()),
                    model=self.model_name,
                    prompt=params.get('openairecognapi_prompt', ''),
                    **_language_kwargs(self.detect_language),
                    response_format="verbose_json",
                    #chunking_strategy='auto',
                    timestamp_granularities=["segment"]
                )
                if not hasattr(transcript, 'segments'):
                    return self._thrid_api()
                for i, it in enumerate(transcript.segments):
                    raws.append(SrtItem(
                        line=len(raws) + 1,
                        start_time=it.start * 1000,
                        end_time=it.end * 1000,
                        text=it.text,
                        time=ms_to_time_string(ms=it.start * 1000) + ' --> ' + ms_to_time_string(
                            ms=it.end * 1000),
                    ))
        except APIConnectionError as e:
            raise StopTask(f' {tr("Unable to connect to API",self.api_url)}\n{e}') from e
        except APIError as e: 
            if re.search(r"insufficient.*?balance",e.message,flags=re.I):
                raise StopTask(tr('The server returned an error message: Insufficient balance',tr("OpenAI Speech to Text"),self.api_url))
            raise
        return raws

    def _thrid_api(self)->Union[List[SrtItem], None]:
        # 发送请求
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
                    # timeout=7200,
                    **_language_kwargs(self.detect_language),
                    response_format="json"
                )
                if not hasattr(transcript, 'text') or not transcript.text or not transcript.text.strip():
                    continue
                raws[i]['text'] = transcript.text
            if self.asr_wait>0:
                time.sleep(self.asr_wait)
        return raws

    def _diarize(self)->Union[List[SrtItem], None]:
        client = OpenAI(
            api_key=params.get('openairecognapi_key', ''),
            base_url=self.api_url
        )
        raws = []
        speaker_list = []
        speaker_name = []
        with open(self.audio_file, 'rb') as file:
            transcript = client.audio.transcriptions.create(
                file=(os.path.basename(self.audio_file), file.read()),
                model=self.model_name,
                **_language_kwargs(self.detect_language),
                chunking_strategy="auto",
                response_format="diarized_json"
            )

            if not hasattr(transcript, 'segments') or not transcript.segments:
                raise StopTask('No support gpt-4o-transcribe-diarize')
            for it in transcript.segments:
                raws.append(SrtItem(
                    line=len(raws) + 1,
                    start_time=it.start * 1000,
                    end_time=it.end * 1000,
                    text=it.text,
                    time=ms_to_time_string(ms=it.start * 1000) + ' --> ' + ms_to_time_string(
                        ms=it.end * 1000),
                ))
                if self.max_speakers>-1:
                    sp = getattr(it,"speaker",'-')
                    speaker_list.append(sp)
                    if sp not in speaker_name:
                        speaker_name.append(sp)

        if speaker_name:
            try:
                #默认未识别出后的回退说话人
                next_spk=f'spk{len(speaker_name)}'
                for i,it in enumerate(speaker_list):
                    if it=='-':
                        speaker_list[i]=next_spk
                    else:
                        speaker_list[i]=f'spk{speaker_name.index(it)}'
                if speaker_list:
                    Path(f'{self.cache_folder}/speaker.json').write_text(json.dumps(speaker_list), encoding='utf-8')
            except Exception as e:
                logger.exception(f'说话人重排序出错，忽略{e}',exc_info=True)
        return raws