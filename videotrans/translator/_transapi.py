import logging
from dataclasses import dataclass
from typing import List, Union
import requests
from tenacity import retry, retry_if_not_exception_type, wait_fixed, stop_after_attempt, before_log, after_log
from videotrans.configure.excepts import TranslateSrtError, NO_RETRY_EXCEPT, StopTask
from videotrans.configure.config import params, logger, settings
from videotrans.translator._base import BaseTrans



@dataclass(repr=False)
class TransAPI(BaseTrans):

    def __post_init__(self):
        super().__post_init__()
        url = params.get('transapi_url','').strip().rstrip('/')
        if len(url)<4:
            raise StopTask(f'API URL is error: {url}')
        if not url.lower().startswith('http'):
            url = f"http://{url}"
        self.api_url = url + ('&' if '?' in url else '/?')

    @retry(retry=retry_if_not_exception_type(NO_RETRY_EXCEPT), stop=(stop_after_attempt(settings.get('retry_nums'))), wait=wait_fixed(2), before=before_log(logger, logging.INFO),after=after_log(logger, logging.INFO))
    def _item_task(self, data: str,prev_text=None,next_text=None) -> str:
        if self._exit(): return
        query_params = {
            "target_language": self.target_code,
            "source_language": self.source_code.split('-')[0] if self.source_code else '',
            "text": data,
            "secret": params.get('transapi_key', ''),
        }
        response = requests.get(
            url=self.api_url,
            params=query_params,
            verify=settings.get("verify_ssl", False),
        )
        logger.debug(f'[TransAPI]返回:{response=}')
        response.raise_for_status()
        jsdata = response.json()
        if jsdata['code'] != 0:
            raise TranslateSrtError(f'{jsdata=}')
        return jsdata['text']
