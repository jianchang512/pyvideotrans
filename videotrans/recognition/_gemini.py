import logging
import random
import time
from dataclasses import dataclass
from pathlib import Path

import httpx
from google import genai
from google.genai import errors, types
from pydub import AudioSegment
from tenacity import (
    after_log,
    before_log,
    retry,
    retry_if_not_exception_type,
    stop_after_attempt,
    wait_fixed,
)

from videotrans.configure.config import logger, params, settings, tr
from videotrans.configure.excepts import (
    NO_RETRY_EXCEPT,
    SpeechToTextError,
    StopRetry,
    StopTask,
)
from videotrans.process._stt_utils import no_space_langs, resegment, resegment_for_clone
from videotrans.process.vad import get_speech_timestamp_silero
from videotrans.recognition._base import BaseRecogn
from videotrans.task.taskcfg import SrtItem
from videotrans.util._srt_parse import ms_to_time_string


def _offset_seconds(value):
    # 时间戳缺失（None）或无法解析时返回 None
    try:
        return float(str(value).strip().removesuffix('s'))
    except ValueError:
        return None


def _text_fallback_words(text, start, end, language):
    # 缺少字级时间戳时按语言生成字词并按字符数分配时间
    if not isinstance(text, str) or not text.strip():
        return []
    tokens = (
        [char for char in text if not char.isspace()]
        if language.lower() in no_space_langs
        else text.split()
    )
    total_chars = sum(len(token) for token in tokens)
    chunk_end = start if end is None else end
    duration = chunk_end - start
    words = []
    current_start = start
    cumulative_chars = 0
    for index, token in enumerate(tokens):
        cumulative_chars += len(token)
        token_end = chunk_end if index == len(tokens) - 1 else (
            start + duration * cumulative_chars / total_chars
        )
        words.append({"word": token, "start": current_start, "end": token_end})
        current_start = token_end
    return words


@dataclass(repr=False)
class GeminiRecogn(BaseRecogn):

    @retry(retry=retry_if_not_exception_type(NO_RETRY_EXCEPT), stop=(stop_after_attempt(settings.get('retry_nums'))), wait=wait_fixed(2), before=before_log(logger, logging.INFO),  after=after_log(logger, logging.INFO))
    def _req(self,file):
        client=None
        audio_file=None
        try:
            api_keys=params.get('gemini_key', '').strip().split(',')
            api_key = api_keys[random.randint(0,len(api_keys)-1)]
            client = genai.Client(
                api_key=api_key,
                http_options = types.HttpOptions(
                    client_args={'proxy': self.proxy_str},
                    async_client_args={'proxy': self.proxy_str},
                ) if self.proxy_str else None
            )
            logger.debug(f'{self.proxy_str=},{self.detect_language=},{self.model_name=}')


            audio_file = client.files.upload(file=file)
            interaction = client.interactions.create(
                model=self.model_name,
                input=[
                    {
                        "type": "audio",
                        "uri": audio_file.uri,
                        "mime_type": audio_file.mime_type,
                    }
                ],
                generation_config={
                    "transcription_config": {
                        "mode": {
                            "type": "verbatim",
                            "timestamp_granularities": ["word"],
                        },
                        "language_codes":[self.detect_language] if self.detect_language !='auto' else []
                    }
                },

            )
            return self.extract_word_annotations(interaction),interaction.output_text
            
        except httpx.ConnectTimeout as e:
            raise StopTask(f' {tr("Unable to connect to remote API","Gemini AI")}\n{e}') from e
        except errors.APIError as e:
            logger.error(str(e))
            if e.code in [400, 403, 404]:
                raise StopRetry(e.message)
            raise
        finally:
            if client:
                if audio_file:
                    try:
                        client.files.delete(
                            name=audio_file.name,
                            config={"http_options": {"timeout": 30000}},
                        )
                    except Exception as e:  # noqa: BLE001
                        logger.warning(f"Failed to delete uploaded file {audio_file.name}: {e}")
                try:
                    client.close()
                except Exception as e:  # noqa: BLE001
                    logger.warning(f"Failed to close Gemini client: {e}")

    def _exec(self)->list[SrtItem] | None:
        srts = self._cut()
        if len(srts) < 1:
            raise SpeechToTextError('VAD error')
        texts = [{
            "start": 0.0,
            "end": 0.0,
            "text": "",
            "words": []
        }]
        _min_speech = max(int(float(settings.get('min_speech_duration_ms', 1000))), 200)
        _max_speech = max(min(int(float(settings.get('max_speech_duration_s', 6)) * 1000), 20000), _min_speech + 1000)
        for it in srts:
            words, _text = self._req(it['filename'])
            offset = it['start_time'] / 1000.0
            words_before = len(texts[0]['words'])
            previous_end = None
            for w in words or ():
                # 跳过缺少文本的词
                if w.text is None or not w.text.strip():
                    continue
                st=_offset_seconds(w.start_offset)
                if st is None:
                    st = previous_end if previous_end is not None else 0.0
                et=_offset_seconds(w.end_offset)
                if et is None or et < st:
                    et = st
                texts[0]['words'].append({"word": w.text, "start": st + offset, "end": et + offset})
                previous_end = et
            # 缺少可用字级时间戳时保留整段识别文本
            if len(texts[0]['words']) == words_before and isinstance(_text, str) and _text.strip():
                chunk_end = it.get('end_time')
                fallback_words = _text_fallback_words(
                    _text,
                    offset,
                    chunk_end / 1000.0 if chunk_end is not None else None,
                    self.detect_language,
                )
                if fallback_words:
                    logger.warning(
                        f"Gemini returned no word timestamps for {it['filename']}"
                    )
                    texts[0]['words'].extend(fallback_words)
            if isinstance(_text, str) and _text.strip():
                self.signal(
                    text=f"{_text[:60]}...\n",
                    type='subtitle'
                )
            if self.asr_wait>0:
                time.sleep(self.asr_wait)
        if texts[0]['words']:
            texts[0]['start'] = min(w['start'] for w in texts[0]['words'])
            texts[0]['end'] = max(w['end'] for w in texts[0]['words'])
        reseg_fun=resegment_for_clone if self.is_for_clone else resegment
        return reseg_fun(texts=texts, language=self.detect_language, max_speech_ms=_max_speech, min_speech_ms=_min_speech, logs_file=f"{self.cache_folder}/gemini-stt.log",words_file=f'{self.cache_folder}/words_timestamp.json')



    def _cut(self):
        audio = AudioSegment.from_wav(self.audio_file)
        _len=len(audio)
        _min_segments=60000  # 最小1分钟
        _max_segments=300000  # 最大5分钟，减少发送次数，避免超频
        if _len<=_max_segments:
            _endraw=ms_to_time_string(ms=_len)
            return [{
                "line":1,
                "text":"",
                "start_time":0,
                "end_time":_len,
                "startraw":'00:00:00,000',
                "endraw":_endraw,
                "time":f'00:00:00,000 --> {_endraw}',
                "filename":self.audio_file
            }]


        kw = {
            "input_wav": self.audio_file,
            "threshold": 0.45,
            "min_speech_duration_ms": _min_segments,
            "max_speech_duration_ms": _max_segments,
            "min_silent_duration_ms": 2000
        }
        speech_timestamps=get_speech_timestamp_silero(**kw)
        if not speech_timestamps:
            logger.warning("VAD returned no speech segments; using the original audio file")
            _endraw=ms_to_time_string(ms=_len)
            return [{
                "line":1,
                "text":"",
                "start_time":0,
                "end_time":_len,
                "startraw":'00:00:00,000',
                "endraw":_endraw,
                "time":f'00:00:00,000 --> {_endraw}',
                "filename":self.audio_file
            }]

        dir_name = f"{self.cache_folder}/clip_{time.time()}"
        Path(dir_name).mkdir(parents=True, exist_ok=True)
        data = []
        for i, (start_ms, end_ms) in enumerate(speech_timestamps):
            startraw = ms_to_time_string(ms=start_ms)
            endraw = ms_to_time_string(ms=end_ms)
            file_name = f"{dir_name}/audio_{i}.wav"
            chunk = audio[start_ms:end_ms]
            chunk.export(file_name, format="wav")
            data.append({
                "line":i + 1,
                "text":"",
                "start_time":start_ms,
                "end_time":end_ms,
                "startraw":startraw,
                "endraw":endraw,
                "time":f'{startraw} --> {endraw}',
                "filename":file_name
            })
        return data


    @staticmethod
    def extract_word_annotations(interaction):
        words = []
        for step in getattr(interaction, "steps", []) or []:
            for content in getattr(step, "content", []) or []:
                for annotation in getattr(content, "annotations", []) or []:
                    if getattr(annotation, "type", None) == "word_info":
                        words.append(annotation)
        return words
