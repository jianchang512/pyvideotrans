import re
from dataclasses import dataclass
from typing import Any
from pathlib import Path

from openai import OpenAI

from videotrans.configure import config
from videotrans.configure.config import  ROOT_DIR
from videotrans.configure.constants import LLAMA_MODEL_MAP, IS_MAC_INTEL
from videotrans.configure.excepts import StopTask
from videotrans.translator._base import BaseTrans
from videotrans.util.help_down import down_file_from_hf
from videotrans.util.help_llama import download_llamacpp_check, activate_llama_server


@dataclass(repr=False)
class LLAMATrans(BaseTrans):
    _uses_batch_context = True
    hy: Any = None

    def __post_init__(self):
        super().__post_init__()
        self.aisendsrt=False
        self.ainame="llama"
        if IS_MAC_INTEL:
            raise RuntimeError('The current channel does not support macOS on Intel-based chips; please use a different channel.')

    def _download(self):
        download_llamacpp_check(self._process_callback)
        if self.model_name not in LLAMA_MODEL_MAP: return

        _obj=LLAMA_MODEL_MAP.get(self.model_name)
        if Path(f'{ROOT_DIR}/models/{_obj["file"]}').exists():return
        down_file_from_hf(
            str(Path(f'{ROOT_DIR}/models/{_obj["file"]}').parent),
            [_obj["url"]],
            self._process_callback,
        )
        return True

    def _item_task(self, data: str,prev_text=None,next_text=None) -> str:
        if self._exit(): return
        activate_llama_server()
        prompt = self._get_prompt(data,prev_text,next_text)
        messages = [{"role": "user", "content": prompt}]
        m=OpenAI(api_key="1234", base_url=f'{config.LLAMA_SERVER_CFG.api_endpoint}/v1')
        response=m.chat.completions.create(**{
                    "model":self.model_name,
                    "timeout":300,
                    "temperature":0.1,
                    "messages":messages
        })
        if response.choices and response.choices[0].message:
            result = (response.choices[0].message.content or "").strip()
            if not result:
                raise StopTask(response)
            result = re.sub(r'<think>(.*?)</think>', '', result, flags=re.I | re.S)
            match = re.search(r'<TRANSLATED_TEXT>(.*?)</TRANSLATED_TEXT>', result, flags=re.S | re.I)
            return match.group(1) if match else result
        raise RuntimeError(str(response))


