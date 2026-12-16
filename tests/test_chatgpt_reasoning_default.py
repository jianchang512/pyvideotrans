from types import SimpleNamespace

import pytest

from videotrans import translator
from videotrans.configure.config import app_cfg, params, settings
from videotrans.task.taskcfg import SrtItem
from videotrans.translator import _base, _openaicompat
from videotrans.translator._chatgpt import ChatGPT

RESPONSES = "https://api.openai.com/v1/responses"
CHAT = "https://api.openai.com/v1"
TRANSLATION = "<TRANSLATE_TEXT>Hello</TRANSLATE_TEXT>"
SRT = (
    "<SRT>1\n00:00:01,000 --> 00:00:02,000\nHello\n\n"
    "2\n00:00:03,000 --> 00:00:04,000\nGoodbye</SRT>"
)


def _chatgpt(monkeypatch, tmp_path, api_url, effort, answer):
    sent = []

    class OpenAI:
        def __init__(self, api_key=None, base_url=None):
            self.responses = SimpleNamespace(create=self._responses)
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(create=self._completion)
            )

        def _responses(self, **kwargs):
            sent.append(kwargs)
            return SimpleNamespace(output_text=answer)

        def _completion(self, **kwargs):
            sent.append(kwargs)
            message = SimpleNamespace(content=answer)
            return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    monkeypatch.setattr(_openaicompat, "OpenAI", OpenAI)
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(_base, "TEMP_ROOT", tmp_path.as_posix())
    for key, value in {
        "chatgpt_key": "test-key",
        "chatgpt_api": api_url,
        "chatgpt_model": "gpt-4.1",
        "chatgpt_max_token": "8192",
        "chatgpt_reasoning_effort": effort,
    }.items():
        monkeypatch.setitem(params, key, value)

    item = SrtItem(
        text="你好",
        line=1,
        time="00:00:01,000 --> 00:00:02,000",
    )
    trans = ChatGPT(
        text_list=[item],
        translate_type=translator.CHATGPT_INDEX,
        source_code="zh-cn",
        target_code="English",
        is_test=True,
    )
    return trans, item, sent


def test_responses_translation_default_omits_reasoning(monkeypatch, tmp_path):
    trans, _, sent = _chatgpt(monkeypatch, tmp_path, RESPONSES, "default", TRANSLATION)

    assert trans._item_task("你好") == "Hello"
    assert "reasoning" not in sent[-1]


@pytest.mark.parametrize("effort", ["none", "low", "high"])
def test_responses_translation_sends_reasoning_effort(monkeypatch, tmp_path, effort):
    trans, _, sent = _chatgpt(monkeypatch, tmp_path, RESPONSES, effort, TRANSLATION)

    assert trans._item_task("你好") == "Hello"
    assert sent[-1]["reasoning"] == {"effort": effort}


@pytest.mark.parametrize("effort", ["default", "low"])
def test_responses_llm_segment_reasoning(monkeypatch, tmp_path, effort):
    trans, item, sent = _chatgpt(monkeypatch, tmp_path, RESPONSES, effort, SRT)
    monkeypatch.setitem(settings, "llm_resegment", False)
    monkeypatch.setitem(settings, "llm_chunk_size", 20)

    assert len(trans.llm_segment([item])) == 2
    if effort == "default":
        assert "reasoning" not in sent[-1]
    else:
        assert sent[-1]["reasoning"] == {"effort": effort}


def test_chat_completions_default_omits_reasoning_effort(monkeypatch, tmp_path):
    trans, _, sent = _chatgpt(monkeypatch, tmp_path, CHAT, "default", TRANSLATION)

    assert trans._item_task("你好") == "Hello"
    assert "reasoning_effort" not in sent[-1]


def test_chat_completions_llm_segment_default_omits_reasoning_effort(
    monkeypatch, tmp_path
):
    trans, item, sent = _chatgpt(monkeypatch, tmp_path, CHAT, "default", SRT)
    monkeypatch.setitem(settings, "llm_resegment", False)
    monkeypatch.setitem(settings, "llm_chunk_size", 20)

    assert len(trans.llm_segment([item])) == 2
    assert "reasoning_effort" not in sent[-1]
