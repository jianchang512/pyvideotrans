# -*- coding: utf-8 -*-
import html
import logging
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List
import httpx
from openai import OpenAI, NotFoundError, AuthenticationError, PermissionDeniedError, BadRequestError, APIConnectionError, APIError
from tenacity import before_log, retry_if_not_exception_type, wait_fixed, stop_after_attempt, after_log, retry

from videotrans.configure._redact import redact
from videotrans.configure.excepts import NO_RETRY_EXCEPT, StopTask
from videotrans.configure.config import logger, settings, ROOT_DIR, tr

from videotrans.task.taskcfg import SrtItem
from videotrans.translator._base import BaseTrans
from videotrans.util._srt_parse import get_subtitle_from_srt, ms_to_time_string
from videotrans.util.help_misc import get_tanslate_type

_OPENAI_CLS = OpenAI
_PERMANENT_STATUS_CODES = frozenset({301, 302, 303, 307, 308, 400, 401, 402, 403, 404, 422})


def _new_http_client(**kwargs):
    """Build an HTTP client that refuses redirects so Bearer credentials and
    subtitle payloads are never replayed to another endpoint or scheme."""
    kwargs.setdefault("follow_redirects", False)
    return httpx.Client(**kwargs)


def _sanitize_error_text(text: str, api_key: str = "") -> str:
    cleaned = str(text or "")
    secret = (api_key or "").strip()
    if secret:
        cleaned = cleaned.replace(secret, "***")
    return redact(cleaned)


def _format_api_error(exc: BaseException, api_key: str = "") -> str:
    status = getattr(exc, "status_code", None)
    body = getattr(exc, "body", None)
    raw = ""
    if isinstance(body, dict):
        nested = body.get("error")
        err_dict = nested if isinstance(nested, dict) else None
        code = body.get("code") or (err_dict.get("code") if err_dict else None)
        msg = body.get("message") or (err_dict.get("message") if err_dict else None)
        if not msg and isinstance(nested, str):
            msg = nested
        if not msg and isinstance(body.get("detail"), str):
            msg = body.get("detail")
        if code and msg and str(code) not in str(msg):
            raw = f"{code}: {msg}"
        elif msg:
            raw = str(msg)
        elif code:
            raw = str(code)
    elif isinstance(body, str) and body.strip():
        lower = body.lower()
        if "<html" in lower or "<!doctype" in lower:
            title_match = re.search(r"<title[^>]*>(.*?)</title>", body, flags=re.I | re.S)
            snippet = title_match.group(1) if title_match else re.sub(r"<[^>]+>", " ", body)
            snippet = re.sub(r"\s+", " ", html.unescape(snippet)).strip()[:200]
            raw = f"HTTP {status}: {snippet}" if status and str(status) not in snippet else (snippet or f"HTTP {status}")
        else:
            raw = re.sub(r"\s+", " ", body).strip()[:300]
    if not raw:
        raw = getattr(exc, "message", "") or str(exc) or (f"HTTP {status}" if status else "API error")
    return _sanitize_error_text(raw, api_key)


@dataclass(repr=False)
class OpenAICampat(BaseTrans):
    use_responses_api: bool = False

    def __post_init__(self):
        super().__post_init__()
        self.temperature=float(settings.get('aitrans_temperature', 1.0))
        try:
            self.max_tokens=int(self.max_tokens)
        except (ValueError,TypeError) as e:
            logger.error(f'当前渠道{self.ainame}设置的最大输出tokens错误，应填写整数，实际填写的是`{self.max_tokens}`\n{e}')
            self.max_tokens=8192

    def _use_responses_api(self) -> bool:
        return bool(
            getattr(self, "use_responses_api", False)
            or (self.ainame == "chatgpt" and self.api_url.rstrip("/").lower().endswith("/responses"))
        )

    def _create_completion(self, kwargs):
        """Issue the chat completion. Overridable so channels can swap the
        transport (e.g. the LiteLLM channel routes through the litellm SDK)
        while reusing the shared prompt building, parsing and error handling.
        """
        if OpenAI is _OPENAI_CLS:
            with _new_http_client() as http_client:
                model = OpenAI(api_key=self.api_key, base_url=self.api_url, http_client=http_client)
                return model.chat.completions.create(**kwargs, extra_body=self.extra_body)
        model = OpenAI(api_key=self.api_key, base_url=self.api_url)
        return model.chat.completions.create(**kwargs, extra_body=self.extra_body)

    def _create_responses(self, kwargs):
        """Issue the Responses API request. Overridable so channels can swap the
        transport while reusing the shared prompt building, parsing and error handling.
        """
        base_url = self.api_url.rstrip("/")
        if base_url.lower().endswith("/responses"):
            base_url = base_url[:-10]
        logger.debug(f'使用响应式端点(responses):{base_url}')
        if OpenAI is _OPENAI_CLS:
            with _new_http_client() as http_client:
                client = OpenAI(api_key=self.api_key, base_url=base_url, http_client=http_client)
                return client.responses.create(**kwargs)
        client = OpenAI(api_key=self.api_key, base_url=base_url)
        return client.responses.create(**kwargs)

    @retry(retry=retry_if_not_exception_type(NO_RETRY_EXCEPT), stop=(stop_after_attempt(settings.get('retry_nums'))), wait=wait_fixed(2), before=before_log(logger, logging.INFO),after=after_log(logger, logging.INFO))
    def _item_task(self, data: str,prev_text=None,next_text=None) -> str:
        """

        Args:
            data: 1. 是AI翻译渠道并且选中了`发送完整字幕`：data是  SRT格式字幕字符串
                 2. 是传统翻译渠道或未选`发送完整字幕`：data是  多行字幕文本字符串

        Returns:
            str

        """
        if self._exit(): return
        if len(self.api_url)<10:
            raise StopTask(f'API URL is error: {self.api_url}')
        
        kwargs={
            "model":self.model_name,
            "timeout":300,
            "temperature":float(self.temperature)
        }
        try:
            message = [
                {
                    'role': 'system',
                    'content': 'You are a top-tier Subtitle Translation Engine.'},
                {
                    'role': 'user',
                    'content': self._get_prompt(data,prev_text,next_text)
                },
            ]
            if self._use_responses_api():
                kwargs["instructions"]=message[0]['content']
                kwargs["input"]=message[1]['content']
                kwargs["max_output_tokens"]=int(self.max_tokens)
                if self.reasoning_effort:
                    kwargs["reasoning"]={"effort":self.reasoning_effort}
                response = self._create_responses(kwargs)
                resp_status = getattr(response, "status", None)
                if resp_status is not None and resp_status != "completed":
                    raise StopTask(
                        f"[{self.ainame}] Incomplete response (status={resp_status}). "
                        "Increase maximum output tokens or reduce subtitle batch size."
                    )
                result = (getattr(response, "output_text", None) or "").strip()
            else:
                # 针对 openai 官方或 GPT模型，使用 max_completion_tokens 参数，其他第三方使用 max_tokens 参数
                if "api.openai.com" in self.api_url or (self.ainame=='chatgpt' and re.match(r'^(gpt|o\d)', self.model_name, flags=re.I)):
                    kwargs["max_completion_tokens"]=int(self.max_tokens)
                else:
                    kwargs["max_tokens"]=int(self.max_tokens)

                if self.reasoning_effort:
                    kwargs["reasoning_effort"]=self.reasoning_effort

                kwargs["messages"]=message
                response = self._create_completion(kwargs)
                choices = getattr(response, "choices", None)
                if not choices:
                    raise StopTask(response)
                choice = choices[0]
                if getattr(choice, "finish_reason", None) == "length":
                    raise StopTask(
                        f"[{self.ainame}] Output token limit reached (finish_reason=length). "
                        "Increase maximum output tokens or reduce subtitle batch size."
                    )
                result = (getattr(choice.message, "content", None) or "").strip()
            if not result:
                raise StopTask(response)
            result = re.sub(r'<think>(.*?)</think>', '', result, flags=re.I | re.S).strip()
            match = re.search(r'<(TRANSLATED?_TEXT)>(.*?)</\1>', result, flags=re.S | re.I)
            if match:
                return match.group(2).strip()
            fence = re.fullmatch(r'```(?:srt|plaintext|text)?[ \t]*\r?\n(.*?)\r?\n```', result, flags=re.S | re.I)
            if fence:
                return fence.group(1).strip()
            return result
        except APIConnectionError as e:
            _msg = _sanitize_error_text(getattr(e, "message", "") or str(e), self.api_key)
            raise StopTask(f'[{self.ainame}] {tr("Unable to connect to API",self.api_url)}\n{_msg}') from None
        except (NotFoundError,AuthenticationError,PermissionDeniedError,BadRequestError) as e:
            for key in ('messages', 'instructions', 'input'):
                kwargs.pop(key, None)
            _msg = _format_api_error(e, self.api_key)
            raise StopTask(f'{_msg}\n{self.api_url}\n{kwargs}\n{self.extra_body}') from None
        except APIError as e:
            status = getattr(e, "status_code", None)
            _msg = _format_api_error(e, self.api_key)
            if status in (301, 302, 303, 307, 308):
                raise StopTask(
                    f"[{self.ainame}] Refused HTTP {status} redirect from {self.api_url} to protect API credentials."
                ) from None
            if status == 402 or re.search(r"insufficient.*?balance", _msg, flags=re.I):
                raise StopTask(
                    tr('The server returned an error message: Insufficient balance', get_tanslate_type(self.translate_type), self.api_url)
                ) from None
            if status in _PERMANENT_STATUS_CODES:
                for key in ('messages', 'instructions', 'input'):
                    kwargs.pop(key, None)
                raise StopTask(f'{_msg}\n{self.api_url}\n{kwargs}\n{self.extra_body}') from None
            e.message = _msg
            if getattr(e, "body", None) is not None and not isinstance(e.body, dict):
                e.body = {"message": _msg}
            elif isinstance(getattr(e, "body", None), dict) and self.api_key and self.api_key in str(e.body):
                e.body = {"message": _msg}
            e.args = (_msg,)
            raise
            

    def llm_segment(self, srt_list,step='')->List[SrtItem]:
        _st=time.time()
        flag="LLM纠错"
        if not step and settings.get('llm_resegment'):
            flag="LLM重新断句替换LLM纠错"
            prompts_template = Path(f'{ROOT_DIR}/videotrans/prompts/resegment/llm_re.txt').read_text(encoding='utf-8').replace('{max_speech_s}',str(settings.get('max_speech_duration_s',5)))
        else:
            prompts_template = Path(f'{ROOT_DIR}/videotrans/prompts/resegment/llm.txt').read_text(encoding='utf-8')
        chunk_size = int(settings.get('llm_chunk_size',40))

        kwargs={
                "model":self.model_name,
                "temperature":self.temperature,
                "timeout":600,   
        }
        if self.reasoning_effort:
            kwargs["reasoning_effort"]=self.reasoning_effort

        if "api.openai.com" in self.api_url or ( self.ainame=='chatgpt' and re.match(r'^(gpt|o\d)', self.model_name, flags=re.I)):
            kwargs["max_completion_tokens"]=int(self.max_tokens)
        else:
            kwargs["max_tokens"]=int(self.max_tokens)


        @retry(retry=retry_if_not_exception_type(NO_RETRY_EXCEPT), stop=(stop_after_attempt(2)),
               wait=wait_fixed(5), before=before_log(logger, logging.INFO),
               after=after_log(logger, logging.INFO))
        def _send(srt):
            nonlocal kwargs
            
            message = [
                {"role": "system", "content": prompts_template},
                {
                    'role': 'user',
                    'content': f"""```srt\n{srt}\n```"""
                }
            ]
            if self._use_responses_api():
                response_kwargs={
                    "model":self.model_name,
                    "temperature":self.temperature,
                    "timeout":600,
                    "instructions":message[0]['content'],
                    "input":message[1]['content'],
                    "max_output_tokens":int(self.max_tokens)
                }
                if self.reasoning_effort:
                    response_kwargs["reasoning"]={"effort":self.reasoning_effort}
                response = self._create_responses(response_kwargs)
                result=response.output_text
            else:
                kwargs["messages"]=message
                response = self._create_completion(kwargs)
                result = response.choices[0].message.content or ""

            match = re.search(r'<SRT>(.*?)</SRT>', re.sub(r'<think>(.*?)</think>', '', result, flags=re.I | re.S), flags=re.S | re.I)
            if match:
                return match.group(1)
            return result.strip()
            
        
        new_sublist = []
        for idx in range(0, len(srt_list), chunk_size):
            self.signal(text=f'[{idx}] {self.ainame} ' + tr("Re-segmenting..."))
            srt_str = "\n\n".join(
                [f"{line + 1}\n{it['time']}\n{it['text']}" for line, it in enumerate(srt_list[idx: idx + chunk_size])])
            new_sublist.append(_send(srt_str))

        _srtlist = get_subtitle_from_srt("\n\n".join(new_sublist), is_file=False)
        # 修正可能存在的时间戳错误
        _len = len(_srtlist)
        for i, it in enumerate(_srtlist):
            _had_edit = False
            if i < _len - 1 and it['end_time'] > _srtlist[i + 1]['start_time']:
                it['end_time'] = _srtlist[i + 1]['start_time']
                _had_edit = True
            if it['start_time'] > it['end_time']:
                it['start_time'] = it['end_time']
                _had_edit = True
            if _had_edit:
                it['startraw'] = ms_to_time_string(ms=it['start_time'])
                it['endraw'] = ms_to_time_string(ms=it['end_time'])
                it["time"] = f"{it['startraw']} --> {it['endraw']}"
        logger.debug(f'{"【二次识别后】"  if step else ""} {flag},原始字幕行:{len(srt_list)}, 新字幕行:{len(_srtlist)}, 用时:{time.time()-_st}s')
        return _srtlist
