from types import SimpleNamespace

import httpx
import openai
import pytest

from videotrans import translator
from videotrans.configure.config import app_cfg, params
from videotrans.configure.excepts import StopTask
from videotrans.task.taskcfg import SrtItem
from videotrans.translator import _base, _openaicompat
from videotrans.translator._chatgpt import ChatGPT

RESPONSES = "https://api.openai.com/v1/responses"
CHAT = "https://api.openai.com/v1"
MODEL = "gpt-4.1"
SUBTITLE_MARKER = "PRIVATE_SUBTITLE_MARKER_7f39"
SYSTEM_PROMPT = "You are a top-tier Subtitle Translation Engine."


def _chatgpt(monkeypatch, tmp_path, api_url, exception):
    class OpenAI:
        def __init__(self, api_key=None, base_url=None):
            self.responses = SimpleNamespace(create=self._raise)
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(create=self._raise)
            )

        def _raise(self, **kwargs):
            raise exception

    monkeypatch.setattr(_openaicompat, "OpenAI", OpenAI)
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(_base, "TEMP_ROOT", tmp_path.as_posix())
    for key, value in {
        "chatgpt_key": "test-key",
        "chatgpt_api": api_url,
        "chatgpt_model": MODEL,
        "chatgpt_max_token": "8192",
        "chatgpt_reasoning_effort": "high",
    }.items():
        monkeypatch.setitem(params, key, value)

    item = SrtItem(
        text=SUBTITLE_MARKER,
        line=1,
        time="00:00:01,000 --> 00:00:02,000",
    )
    return ChatGPT(
        text_list=[item],
        translate_type=translator.CHATGPT_INDEX,
        source_code="zh-cn",
        target_code="English",
        is_test=True,
    )


def _api_error(exception_class, status_code, message):
    request = httpx.Request("POST", RESPONSES)
    response = httpx.Response(status_code, request=request)
    return exception_class(
        message,
        response=response,
        body={"message": message},
    )


@pytest.mark.parametrize(
    "exception_class,status_code,message",
    [
        (openai.BadRequestError, 400, "Unsupported parameter: 'temperature'"),
        (openai.AuthenticationError, 401, "Invalid API key"),
        (openai.PermissionDeniedError, 403, "Permission denied"),
        (openai.NotFoundError, 404, "Model not found"),
    ],
)
def test_responses_error_omits_prompt_text(
    monkeypatch, tmp_path, exception_class, status_code, message
):
    trans = _chatgpt(
        monkeypatch,
        tmp_path,
        RESPONSES,
        _api_error(exception_class, status_code, message),
    )

    with pytest.raises(StopTask) as error:
        trans._item_task(SUBTITLE_MARKER)

    error_text = str(error.value)
    assert message in error_text
    assert RESPONSES in error_text
    assert MODEL in error_text
    assert SYSTEM_PROMPT not in error_text
    assert SUBTITLE_MARKER not in error_text
    assert "'instructions'" not in error_text
    assert "'input'" not in error_text


def test_chat_completions_error_still_omits_messages(monkeypatch, tmp_path):
    message = "Unsupported parameter: 'temperature'"
    trans = _chatgpt(
        monkeypatch,
        tmp_path,
        CHAT,
        _api_error(openai.BadRequestError, 400, message),
    )

    with pytest.raises(StopTask) as error:
        trans._item_task(SUBTITLE_MARKER)

    error_text = str(error.value)
    assert message in error_text
    assert CHAT in error_text
    assert MODEL in error_text
    assert SYSTEM_PROMPT not in error_text
    assert SUBTITLE_MARKER not in error_text
    assert "'messages'" not in error_text
