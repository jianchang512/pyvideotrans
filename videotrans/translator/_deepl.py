# -*- coding: utf-8 -*-
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Union

import deepl
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_not_exception_type, before_log, after_log

from videotrans.configure.config import params, logger, settings, TEMP_ROOT, tr
from videotrans.configure.excepts import NO_RETRY_EXCEPT, StopTask, TranslateSrtError
from videotrans.translator._base import BaseTrans



@dataclass(repr=False)
class DeepL(BaseTrans):
    def __post_init__(self):
        super().__post_init__()
        self.api_url = None if not params.get('deepl_api') else params.get('deepl_api','').rstrip('/')
        self.glossary = (params.get('deepl_gid') or '').strip() or None

    def _get_key(self, it) -> str:
        # 术语表会影响译文，更换后不能复用旧缓存；未使用术语表时缓存键不变
        return super()._get_key([self.glossary, it] if self.glossary else it)

    @retry(retry=retry_if_not_exception_type(NO_RETRY_EXCEPT), stop=(stop_after_attempt(settings.get('retry_nums'))), wait=wait_fixed(2), before=before_log(logger, logging.INFO),after=after_log(logger, logging.INFO))
    def _item_task(self, data: str,prev_text=None,next_text=None) -> str:
        if self._exit(): return
        text =data.strip()

        deepltranslator = deepl.Translator(params.get('deepl_key',''), server_url=self.api_url)

        target_code = self.target_code.upper()
        if target_code == 'EN':
            target_code = 'EN-US'
        elif target_code == 'ZH-CN':
            target_code = 'ZH-HANS'
        elif target_code == 'ZH-TW':
            target_code = 'ZH-HANT'
        elif target_code == 'PT':
            target_code = 'PT-PT'
        sourcecode = self.source_code.upper() if self.source_code else None
        if sourcecode == 'AUTO':
            # 自动检测: 不传 source_lang; 使用术语表时需要具体源语言, 取语音识别检测到的语言
            detect_file = Path(f'{TEMP_ROOT}/detect_language_source_{self.uuid}.txt')
            sourcecode = detect_file.read_text(encoding='utf-8').strip().upper() if self.glossary and detect_file.is_file() else None
        sourcecode = sourcecode.split('-')[0] if sourcecode  else None
        if self.glossary and sourcecode is None:
            raise StopTask(tr('Please select a source language to use the DeepL glossary'))
        try:
            result = deepltranslator.translate_text(
                text,
                source_lang=sourcecode ,
                target_lang=target_code,
                glossary=self.glossary
            )
            logger.debug(f'[DeepL]返回:{result=}')
            return result.text
        except deepl.exceptions.DeepLException as e:
            raise TranslateSrtError(getattr(e,'message',str(e)) + f' {sourcecode=},{target_code=}') from e

