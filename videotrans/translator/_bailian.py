import re
from dataclasses import dataclass, field
from typing import List, Union
import dashscope
import httpx
from videotrans.configure.excepts import TranslateSrtError
from videotrans.configure.config import params, logger
from videotrans.translator import get_source_target_code, CHATGPT_INDEX
from videotrans.translator._base import BaseTrans
from videotrans.util.help_misc import bailian_glossary
from openai import OpenAI


@dataclass(repr=False)
class BianlianMT(BaseTrans):

    def __post_init__(self):
        super().__post_init__()
        self.ainame="bailian"
        spaceid=params.get('bailian_spaceid', '').strip()
        self.model_name=params.get('bailian_model', 'qwen-mt-turbo')
        if self.model_name=='qwen-turbo':
            self.model_name='qwen-mt-turbo'
        # 非 qwen-mt 则为其他文字生成模型，需要语言名称
        if not self.model_name.startswith('qwen-mt'):
            _, target_language = get_source_target_code(show_target=self.common_target_code, translate_type=CHATGPT_INDEX)
            self.prompt=self._set_context(target_language)

        self.api_url = 'https://dashscope.aliyuncs.com/api/v1'
        if spaceid and  not spaceid.startswith('http'):
            self.api_url = f'https://{spaceid}.cn-beijing.maas.aliyuncs.com/api/v1'
        elif spaceid and spaceid.startswith('http'):
            self.api_url = spaceid.strip().strip('/')
        dashscope.base_http_api_url = self.api_url


    def _item_task(self, data: str,prev_text=None,next_text=None) -> str:
        if self._exit(): return
        text = data

        if not self.model_name.startswith('qwen-mt'):
            return self._openai(text,prev_text,next_text)
        messages = [
            {
                "role": "user",
                "content":text
            }
        ]
        logger.debug(f'qwen-mt请求:{self.model_name=}')

        translation_options = {
            "source_lang": "auto" if not self.source_code else self.source_code.split('-')[0],
            "target_lang": self.target_code.split('-')[0]
        }
        # 术语表
        term=bailian_glossary()
        if term:
            translation_options['terms']=term
        if params.get("bailian_domains"):
            translation_options['domains']=params.get("bailian_domains")


        response = dashscope.Generation.call(
            # 若没有配置环境变量，请用阿里云百炼API Key将下行替换为：api_key="sk-xxx",
            api_key=params.get('bailian_key',''),
            model=self.model_name,
            messages=messages,
            result_format='message',
            translation_options=translation_options
        )
        if response.code or not response.output:
            raise TranslateSrtError(response.message)
        if not response.output.choices:
            raise TranslateSrtError(f'qwen-mt returned empty choices')
        logger.debug(f'qwen-mt返回响应:{response.output.choices[0].message.content}')
        return response.output.choices[0].message.content

    def _openai(self,text,prev_text=None,next_text=None):
        if self.api_url.endswith('/api/v1'):
            self.api_url=self.api_url.replace('/api/v1','/compatible-mode/v1')
        elif not self.api_url.endswith('/v1'):
            self.api_url=self.api_url+'/compatible-mode/v1'

        
        context_info=''
        if prev_text or next_text:
            context_info+='<CONTEXT>'
            if prev_text:
                context_info+=f'\nPREV: \n{prev_text}\n'
            if next_text:
                context_info+=f'\nNEXT: \n{next_text}\n'
            context_info+='</CONTEXT>'
        item_prompt=self.prompt.replace('{batch_input}', f'{text}').replace('{context_info}',context_info)
        message = [
            {
                'role': 'system',
                'content':'You are a top-tier Subtitle Translation Engine.'},
            {
                'role': 'user',
                'content': item_prompt
                },
        ]

        try:
            client = OpenAI(
                # 各地域的API Key不同。获取API Key：https://www.alibabacloud.com/help/zh/model-studio/get-api-key
                # 若没有配置环境变量，请用阿里云百炼API Key将下行替换为：api_key="sk-xxx",
                api_key=params.get('bailian_key',''),
                # 以下为新加坡地域URL，调用时请将{WorkspaceId}替换为真实的业务空间ID，各地域的URL不同。
                base_url=self.api_url,
                http_client=httpx.Client(proxy=None)
            )
            kwargs={
                "model":self.model_name,
                "messages":message
            }
            effort=params.get('bailian_reasoning_effort')
            if effort!='default':
                kwargs["reasoning_effort"]=effort
                kwargs["extra_body"]={"enable_thinking": effort != 'none'}
            logger.debug(f'[bailian]: {self.model_name=},reasoning_effort={effort}')
            response = client.chat.completions.create(**kwargs)
            logger.debug(f'{response=}')
            if not response or not response.choices or not response.choices[0] or not response.choices[0].message.content:
                raise TranslateSrtError(f'qwen-mt returned empty choices {response}')

            result = response.choices[0].message.content
            match = re.search(r'<TRANSLATED_TEXT>(.*?)</TRANSLATED_TEXT>', result, re.S)
            if match:
                return match.group(1)
            return result
        except Exception as e:
            logger.exception(e,exc_info=True)
            raise

