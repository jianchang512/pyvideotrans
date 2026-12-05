import logging
import random
import re,httpx
from dataclasses import dataclass, field
from typing import List, Union
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_not_exception_type, before_log, after_log
from videotrans.configure.excepts import NO_RETRY_EXCEPT, TranslateSrtError, StopTask
from videotrans.configure.config import tr,settings,params,logger
from videotrans.translator._base import BaseTrans
from google import genai
from google.genai import types,errors


@dataclass(repr=False)
class Gemini(BaseTrans):

    def __post_init__(self):
        super().__post_init__()
        self.ainame='gemini'
        self.model_name = params.get("gemini_model",'gemini-flash-latest')
        self.prompt=self._set_context()


    @retry(retry=retry_if_not_exception_type(NO_RETRY_EXCEPT), stop=(stop_after_attempt(settings.get('retry_nums'))), wait=wait_fixed(2), before=before_log(logger, logging.INFO),after=after_log(logger, logging.INFO))
    def _item_task(self, data: str,prev_text=None,next_text=None) -> str:
        if self._exit(): return
        text = data
        client=None
        try:
            model = params.get("gemini_model","gemini-flash-latest")
            effort = params.get("gemini_reasoning_effort","default")
            generation_config={
                "max_output_tokens":int(params.get("gemini_max_token",16384))
            }
            if effort!='default':
                generation_config["thinking_level"]=effort
            
            api_keys=params.get('gemini_key', '').strip().split(',')
            api_key = api_keys[random.randint(0,len(api_keys)-1)]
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
            message=self.prompt.replace('{batch_input}', f'{text}').replace('{context_info}',context_info)
            result = client.interactions.create(
                model=model,
                input=message,
                system_instruction="You are a top-tier Subtitle Translation Engine.",
                generation_config=generation_config
            )
            if not result:
                logger.warning(f'[gemini]请求失败')
                raise TranslateSrtError(f"[Gemini]result is empty")

            match = re.search(r'<TRANSLATED_TEXT>(.*?)(?:</TRANSLATED_TEXT>|$)',
                              re.sub(r'<think>(.*?)</think>', '', result.output_text, flags=re.I | re.S), re.S | re.I)
            if match:
                return match.group(1)
            raise TranslateSrtError(f"Gemini result is emtpy")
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