import logging,re
from dataclasses import dataclass
from typing import Union, Dict, List

from openai import OpenAI, AuthenticationError, PermissionDeniedError, NotFoundError,APIConnectionError,APIError
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_not_exception_type, before_log, after_log

from videotrans.configure.config import tr,params, logger, settings
from videotrans.configure.excepts import NO_RETRY_EXCEPT, StopTask
from videotrans.tts._base import BaseTTS
from videotrans.util.help_misc import vail_file

# Lokutor serves OpenAI's POST /v1/audio/speech. It ignores the model name and "instructions",
# and takes up to 5,000 characters per request (one subtitle line is far less).
LOKUTOR_API = 'https://api.lokutor.com/v1'


@dataclass(repr=False)
class LokutorTTS(BaseTTS):
    def __post_init__(self):
        super().__post_init__()
        self.speed=self.get_speed()


    @retry(retry=retry_if_not_exception_type(NO_RETRY_EXCEPT), stop=(stop_after_attempt(settings.get('retry_nums'))), wait=wait_fixed(2), before=before_log(logger, logging.INFO), after=after_log(logger, logging.INFO))
    def _run(self, data_item: Union[Dict, List, None], idx: int = -1) -> Union[str, None]:
        if vail_file(data_item['filename']):return
        try:
            client = OpenAI(api_key=params.get('lokutor_key', ''), base_url=LOKUTOR_API)
            with client.audio.speech.with_streaming_response.create(
                    model='tts-1',
                    voice=data_item['role'],
                    input=data_item['text'],
                    speed=self.speed,
                    response_format="wav"
            ) as response:
                with open(data_item['filename'] + ".wav", 'wb') as f:
                    for chunk in response.iter_bytes():
                        f.write(chunk)
            self.convert_to_wav(data_item['filename'] + ".wav", data_item['filename'])
        except APIConnectionError as e:
            raise StopTask(f'[Lokutor] {tr("Unable to connect to API",LOKUTOR_API)}\n{e}') from e
        except (NotFoundError,AuthenticationError, PermissionDeniedError) as e:
            raise StopTask(e.message)
        except APIError as e:
            # 402: the account has run out of credit, so retrying cannot help
            if getattr(e, 'status_code', None) == 402 or re.search(r"insufficient.*?balance",e.message,flags=re.I):
                raise StopTask(tr('The server returned an error message: Insufficient balance','Lokutor',LOKUTOR_API))
            raise
