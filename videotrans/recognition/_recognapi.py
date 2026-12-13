import json
import re
import time
from dataclasses import dataclass
from typing import List, Union

import requests
from videotrans.util._secure_request import secure_request
from videotrans.configure.excepts import StopRetry, SpeechToTextError
from videotrans.configure.config import tr, params, app_cfg, logger, settings
from videotrans.recognition._base import BaseRecogn
from videotrans.task.taskcfg import SrtItem
from videotrans.configure import constants
from videotrans.util._srt_parse import get_srt_from_list, get_subtitle_from_srt, ms_to_time_string

"""
            请求发送：以二进制形式发送键名为 audio 的wav格式音频数据，采样率为16k、通道为1
            requests.post(api_url, files={"audio": open(audio_file, 'rb')},data={"language":2位语言代码})

            失败时返回
            res={
                "code":1,
                "msg":"错误原因"
            }

            成功时返回
            res={
                "code":0,
                "data":srt格式字符串
            }
"""

RETRY_NUMS = settings.get('retry_nums')
RETRY_DELAY = 10


@dataclass(repr=False)
class APIRecogn(BaseRecogn):

    def __post_init__(self):
        super().__post_init__()
        api_url = params.get('recognapi_url', '').strip().rstrip('/')

        if not api_url.lower().startswith('http'):
            api_url = f'http://{api_url}'

        if params.get('recognapi_key'):
            if '?' in api_url:
                api_url += f'&sk={params.get("recognapi_key", "")}'
            else:
                api_url += f'?sk={params.get("recognapi_key", "")}'

        self.api_url = api_url

    def _exec(self) -> Union[List[SrtItem], None]:
        if self._exit():  return
        with open(self.audio_file, 'rb') as f:
            chunk = f.read()
        files = {"audio": chunk}
        self.signal(
            text=tr("Recognition may take a while, please be patient"))

        res = secure_request('POST', 'recognapi_recogn', f"{self.api_url}", data={"language": self.detect_language}, files=files, timeout=1200)
        res.raise_for_status()
        content_type = res.headers.get('Content-Type','')
        if 'application/json' not in content_type:
            raise SpeechToTextError(res.text or res)

        res = res.json()
        if "code" not in res or res['code'] != 0:
            raise SpeechToTextError(f'{res["msg"]}')
        if "data" not in res or len(res['data']) < 1:
            testdata={
                "code":0,
                "data":"SRT格式字符串"
            }
            testdata=json.dumps(testdata,ensure_ascii=False)
            raise SpeechToTextError(f'识别出错,应返回类似数据:\n{testdata}\n\n但实际返回: {res}')
        # data may be an SRT string (the documented format) or a list of subtitle dicts
        self.signal(
            text=get_srt_from_list(res['data']) if isinstance(res['data'], list) else res['data'],
            type='replace_subtitle'
        )

        if isinstance(res['data'],list):
            data=[f'{i+1}\n{it["time"]}\n{it["text"]}' for i,it in enumerate(res['data'])]
            data="\n\n".join(data)
        else:
            data=res['data']
        
        return get_subtitle_from_srt(data, is_file=False)
        

