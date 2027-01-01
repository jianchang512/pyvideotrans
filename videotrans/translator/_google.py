import html
import logging
import re
import urllib
from dataclasses import dataclass
from pathlib import Path

import requests
from tenacity import (
    after_log,
    before_log,
    retry,
    retry_if_not_exception_type,
    stop_after_attempt,
    wait_fixed,
)

from videotrans.configure.config import TEMP_ROOT, logger, settings, tr,ROOT_DIR
from videotrans.configure.excepts import NO_RETRY_EXCEPT, TranslateSrtError
from videotrans.translator._base import BaseTrans

_RESULT_CONTAINER = re.compile(
    r'<div\s+class=["\']result-container["\']>(.*?)</div>', re.IGNORECASE | re.DOTALL
)
_NUMBERED_LINE = re.compile(r"^\[(\d+)]\s?(.*)$")


@dataclass(repr=False)
class Google(BaseTrans):
    def _get_cache(self, it):
        result = super()._get_cache(it)
        if result and isinstance(it, list) and len(it) > 1:
            actual = len(result.strip().splitlines())
            if actual != len(it):
                logger.warning(
                    "[Google] 缓存译文行数不完整，重新翻译: expected=%s actual=%s",
                    len(it),
                    actual,
                )
                return None
        return result

    def _request_translation(self, data: str) -> str:
        text = urllib.parse.quote(data)

        source_code = (
            "auto"
            if not self.source_code or self.source_code == "auto"
            else self.source_code
        )

        if (
            source_code == "auto"
            and Path(f"{TEMP_ROOT}/detect_language_source_{self.uuid}.txt").is_file()
        ):
            source_code = (
                Path(f"{TEMP_ROOT}/detect_language_source_{self.uuid}.txt")
                .read_text(encoding="utf-8")
                .strip()
                .split("-")[0]
            )
        if source_code == "zh":
            source_code = "zh-TW"

        url = f"https://translate.google.com/m?sl={source_code}&tl={self.target_code}&hl={self.target_code}&q={text}"
        logger.debug(f"[Google] {self.target_code=} {self.source_code=}")
        headers = {
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,zh-TW;q=0.7,zh-HK;q=0.6,ja;q=0.5",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
            "sec-ch-ua-mobile": "?1",
            "sec-ch-ua-model": "iPhone",
            "sec-ch-ua-platform": "iOS",
            "sec-ch-ua-platform-version": "18.5",
        }
        # 自定义 cookie，规避 google 429
        if Path(f'{ROOT_DIR}/google-cookie.txt').is_file():
            headers['cookie']=Path(f'{ROOT_DIR}/google-cookie.txt').read_text(encoding="utf-8")

        response = requests.get(
            url,
            headers=headers,
            verify=settings.get("verify_ssl", False),
            timeout=(10, 30),
        )
        response.raise_for_status()
        logger.debug(f"[Google]返回code:{response.status_code=}")

        match = _RESULT_CONTAINER.search(response.text)
        if not match:
            raise TranslateSrtError(f"{tr('Google Translate error')}\n{response.text=}")

        result = re.sub(r"<br\s*/?>", "\n", match.group(1), flags=re.IGNORECASE)
        result = re.sub(r"<[^>]+>", "", result)
        return html.unescape(result)

    # 实际发出请求获取结果
    @retry(
        retry=retry_if_not_exception_type(NO_RETRY_EXCEPT),
        stop=(stop_after_attempt(settings.get("retry_nums"))),
        wait=wait_fixed(2),
        before=before_log(logger, logging.INFO),
        after=after_log(logger, logging.INFO),
    )
    def _item_task(self, data: str, prev_text=None, next_text=None) -> str:
        if self._exit():
            return
        result = self._request_translation(data)
        numbered_lines = [_NUMBERED_LINE.fullmatch(line) for line in data.splitlines()]
        if len(numbered_lines) < 2 or not all(numbered_lines):
            return result

        result_lines = result.strip().splitlines()
        if len(result_lines) == len(numbered_lines):
            return result

        logger.warning(
            "[Google] 批量译文行数不完整，逐行重试: expected=%s actual=%s",
            len(numbered_lines),
            len(result_lines),
        )
        recovered = []
        for match in numbered_lines:
            translated = self._request_translation(match.group(2)).strip()
            if not translated:
                raise TranslateSrtError(tr("Translate result is empty") + f"\n{self=}")
            recovered.append(f"[{match.group(1)}] {' '.join(translated.splitlines())}")
        return "\n".join(recovered)
