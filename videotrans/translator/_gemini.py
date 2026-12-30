import logging
import re,httpx
from dataclasses import dataclass, field
from typing import List, Union
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_not_exception_type, before_log, after_log
from videotrans.configure.excepts import NO_RETRY_EXCEPT, TranslateSrtError, StopTask
from videotrans.configure.config import tr,settings,params,logger
from videotrans.translator._base import BaseTrans
from videotrans.util.help_misc import choose_gemini_api_key
from google import genai
from google.genai import types,errors


def _srt_block_headers(text: str) -> list[tuple[str, str]]:
    headers = []
    for block in re.split(r'\n[^\S\n]*\n', '\n'.join(text.splitlines()).strip()):
        lines = block.strip().split('\n', 2)
        if len(lines) != 3 or not lines[0].strip().isdecimal() or not lines[2].strip():
            return []
        headers.append((lines[0].strip(), lines[1].strip()))
    return headers


@dataclass(repr=False)
class Gemini(BaseTrans):
    _uses_batch_context = True

    def __post_init__(self):
        super().__post_init__()
        self.ainame='gemini'
        self.model_name = params.get("gemini_model",'gemini-flash-latest')


    @retry(retry=retry_if_not_exception_type(NO_RETRY_EXCEPT), stop=(stop_after_attempt(settings.get('retry_nums'))), wait=wait_fixed(2), before=before_log(logger, logging.INFO),after=after_log(logger, logging.INFO))
    def _item_task(self, data: str,prev_text=None,next_text=None) -> str:
        if self._exit(): return
        client=None
        try:
            model = params.get("gemini_model","gemini-flash-latest")
            effort = params.get("gemini_reasoning_effort","default")
            generation_config={
                "max_output_tokens":int(params.get("gemini_max_token",16384))
            }
            if effort!='default':
                generation_config["thinking_level"]=effort
            
            api_key = choose_gemini_api_key(params.get('gemini_key', ''))
            client = genai.Client(
                api_key=api_key,
                http_options = types.HttpOptions(
                    client_args={'proxy': self.proxy_str},
                    async_client_args={'proxy': self.proxy_str},
                ) if self.proxy_str else None
            )
            
            context_info=''
            if prev_text or next_text:
                context_info+='<CONTEXT>'
                if prev_text:
                    context_info+=f'\nPREV: \n{prev_text}\n'
                if next_text:
                    context_info+=f'\nNEXT: \n{next_text}\n'
                context_info+='</CONTEXT>'
            message= self._get_prompt(data,prev_text,next_text)
            result = client.interactions.create(
                model=model,
                input=message,
                system_instruction="You are a top-tier Subtitle Translation Engine.",
                generation_config=generation_config
            )
            if not result:
                logger.warning(f'[gemini]请求失败')
                raise TranslateSrtError(f"[Gemini]result is empty")

            text = re.sub(r'<think>(.*?)</think>', '', result.output_text or '', flags=re.I | re.S).strip()
            match = re.search(r'<TRANSLATED_TEXT>(.*?)(?:</TRANSLATED_TEXT>|$)', text, re.S | re.I)
            if match:
                if match.group(1).strip():
                    return match.group(1)
            elif self.aisendsrt:
                # The SRT parser also accepts prose. Only trust a bare reply when
                # it preserves every index and timestamp in the requested batch.
                headers = _srt_block_headers(text)
                if headers and headers == _srt_block_headers(data):
                    return text
            raise TranslateSrtError(f"Gemini result is empty or invalid:\n{result=}")
        except httpx.ConnectTimeout as e:
            raise StopTask(f' {tr("Unable to connect to remote API","Gemini AI")}\n{e}') from e
        except errors.APIError as e:
            logger.warning(f'{e=}')
            if e.code in [400,403,404,429,500]:
                raise StopTask(e.message)
            raise TranslateSrtError(e.message)
        finally:
            if client:
                client.close()
