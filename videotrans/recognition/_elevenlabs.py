from dataclasses import dataclass
from typing import List, Union

import httpx
from elevenlabs import ElevenLabs
from elevenlabs.core import ApiError

from videotrans.configure.config import params, settings, logger
from videotrans.configure.excepts import SpeechToTextError
from videotrans.process._stt_utils import resegment,resegment_for_clone
from videotrans.recognition._base import BaseRecogn
from videotrans.task.taskcfg import SrtItem


@dataclass(repr=False)
class ElevenLabsRecogn(BaseRecogn):

    def _exec(self) -> Union[List[SrtItem], None]:
        if self._exit(): return

        language_code = self.detect_language.split('-')[
            0] if self.detect_language and self.detect_language != 'auto' else None
        try:
            with open(self.audio_file, 'rb') as file:
                file_object = file.read()
            client = ElevenLabs(
                api_key=params.get('elevenlabstts_key', ''),
                httpx_client=httpx.Client(proxy=self.proxy_str)
            )

            logger.debug(f'{language_code=}')
            res = client.speech_to_text.convert(
                model_id=self.model_name,
                file=file_object,
                language_code=language_code,
            )
        except ApiError as e:
            raise SpeechToTextError(e.body)
        else:
            text_words = [{
                'text': '',
                'words': []
            }]
            logger.debug(f'elevenlabs{res=}\n')
            previous_end = None
            for it in res.words:
                if it.type == 'audio_event':
                    continue
                if not it.text.strip(): continue
                start = it.start
                if start is None:
                    start = previous_end if previous_end is not None else 0.0
                end = it.end
                if end is None or end < start:
                    end = start
                text_words[0]['words'].append({"start": start, "end": end, "word": it.text})
                previous_end = end

            min_speech = max(int(float(settings.get('min_speech_duration_ms', 1000))), 200)
            # 最长片段不得大于25s,并且不得小于 _min_speech
            max_speech = min(int(float(settings.get('max_speech_duration_s', 6)) * 1000), 25000)
            if max_speech <= min_speech:
                max_speech = min_speech + 1000
            reseg_fun=resegment_for_clone if self.is_for_clone else resegment
            return reseg_fun(texts=text_words, language=language_code or 'en', max_speech_ms=max_speech, min_speech_ms=min_speech, words_file=f'{self.cache_folder}/words_timestamp.json')
