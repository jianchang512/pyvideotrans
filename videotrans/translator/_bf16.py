import os
import re
from dataclasses import dataclass

from openai import APIError

from videotrans.configure.config import params, tr
from videotrans.configure.constants import BF16_MODELS
from videotrans.configure.excepts import StopTask, TranslateSrtError
from videotrans.translator._openaicompat import OpenAICampat
from videotrans.util._srt_parse import srt_str_to_listdict
from videotrans.util.help_misc import get_md5, serial


_INVALID_BATCH = 'The translation is incomplete or changed the subtitle numbers or timestamps. Try a smaller batch.'


@dataclass(repr=False)
class BF16(OpenAICampat):
    def __post_init__(self):
        self.ainame = 'bf16'
        self.api_url = 'https://api.bf16.ai/v1'
        self.api_key = (params.get('bf16_key') or '').strip()
        self.model_name = ((self.model_name or '').strip()
                           or (params.get('bf16_model') or '').strip()
                           or BF16_MODELS.split(',')[0])
        self.max_tokens = 16384
        super().__post_init__()

    def _get_key(self, it):
        # Neighbouring cues and the glossary can change even if this batch did not.
        if not hasattr(self, '_context_hash'):
            context = [(cue.get('time'), cue['text']) for cue in (self.text_list or [])]
            self._context_hash = get_md5(serial([self._get_prompt(''), context]))
        return super()._get_key([self._context_hash, it])

    def _create_completion(self, kwargs):
        # Never fall back to credentials from the OpenAI environment.
        if not self.api_key:
            raise StopTask(tr('Please input Secret'))
        if os.environ.get('OPENAI_CUSTOM_HEADERS'):
            raise StopTask(tr('Unset OPENAI_CUSTOM_HEADERS before using bf16.ai '
                              'to avoid sending headers meant for another service.'))
        try:
            response = super()._create_completion(kwargs)
        except APIError as exc:
            # The Test dialog includes the traceback, including upstream errors.
            if self.api_key in str(exc):
                raise StopTask(str(exc).replace(self.api_key, '***')) from None
            raise
        if not response.choices:
            raise StopTask(tr('Translate result is empty'))
        choice = response.choices[0]
        if choice.finish_reason == 'length':
            raise StopTask(tr(_INVALID_BATCH))
        if not (choice.message.content or '').strip():
            raise StopTask(tr('Translate result is empty'))
        return response

    def _item_task(self, data: str, prev_text=None, next_text=None) -> str:
        result = super()._item_task(data, prev_text, next_text)
        if not result or self._exit():
            return ''
        if not self.aisendsrt:
            # When all lines are numbered, an omitted middle line is identifiable.
            # Otherwise keep BaseTrans's usual short-batch handling.
            lines = result.strip().splitlines()
            ids = re.findall(r'(?m)^\[(\d+)\]', result.strip())
            if ids and len(ids) == len(lines):
                numbered = dict(zip(map(int, ids), lines))
                count = len(data.splitlines())
                if len(numbered) != len(lines) or max(numbered) >= count:
                    raise TranslateSrtError(tr(_INVALID_BATCH))
                return '\n'.join(numbered.get(i, f'[{i}]') for i in range(count))
            return result

        # The SRT parser renumbers cues and its plain-text fallback can
        # invent timestamps. Check the raw headers before caching a batch.
        header = r'(?m)^(\d+)\r?\n([^\r\n]+ --> [^\r\n]+)\r?$'
        expected = re.findall(header, data)
        cues = srt_str_to_listdict(result)
        if (not cues or len(cues) != len(expected) or re.findall(header, result) != expected
                or any(not cue['text'] for cue in cues)):
            raise TranslateSrtError(tr(_INVALID_BATCH))
        return result

    def _run_srt(self, split_source_text):
        result = super()._run_srt(split_source_text)
        if result:
            # Parsing restarts at 1 for every batch. Keep the original cue IDs.
            for source, translated in zip(self.text_list, result):
                translated['line'] = source['line']
        return result
