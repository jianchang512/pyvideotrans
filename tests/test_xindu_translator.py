"""Offline verification of Xindu translator and shared OpenAI-compatible safeguards."""
import json
import traceback
from unittest.mock import MagicMock

import httpx
import openai
import pytest
from tenacity import stop_after_attempt, wait_none

from videotrans import get_class, translator
from videotrans.configure._default_params import channel_default_params
from videotrans.configure._redact import redact
from videotrans.configure.config import app_cfg, params, settings
from videotrans.configure.excepts import StopTask, TranslateSrtError, get_msg_from_except
from videotrans.translator import _base, _constants, _openaicompat
from videotrans.translator._localllm import LocalLLM
from videotrans.translator._xindu import Xindu
from videotrans.winform import xindu

MODEL = "vendor/text-model"
KEY = "synthetic-xindu-secret-key"
TIMES = ["00:00:00,250 --> 00:00:02,100", "00:00:03,010 --> 00:00:04,500"]
SRT = f"1\n{TIMES[0]}\nHello\nthere\n\n2\n{TIMES[1]}\nThanks"


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    for k, v in dict(
        xindu_key=KEY,
        xindu_protocol="responses",
        xindu_model=MODEL,
        xindu_models=[MODEL],
        xindu_max_token=2048,
    ).items():
        monkeypatch.setattr(params, k, v)
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(app_cfg, "exit_soft", False)
    monkeypatch.setattr(settings, "aisendsrt", True)
    monkeypatch.setattr(settings, "translation_wait", 0)
    monkeypatch.setattr(_base, "TEMP_ROOT", tmp_path.as_posix())
    monkeypatch.setattr(params, "save", lambda: None)
    monkeypatch.setattr(_openaicompat.OpenAICampat._item_task.retry, "wait", wait_none())
    monkeypatch.setattr(_openaicompat.OpenAICampat._item_task.retry, "stop", stop_after_attempt(2))


def test_registration_and_key_scoped_defaults(monkeypatch):
    from videotrans.ui.menu_list import MENU_CFG_AGG

    registry = translator.ID_NAME_DICT
    indices = [v for k, v in vars(_constants).items() if k.endswith("_INDEX")]
    assert sorted(indices) == list(registry) == list(range(len(registry)))

    index = translator.XINDU_INDEX
    assert index == 55
    assert translator.AI_TRANS_CHANNELS.count(index) == 1
    assert translator.TRANSLASTE_NAME_LIST[index] == "Xindu"
    assert registry[index].key_name == "xindu_key"
    assert registry[index].win == "xindu"
    assert get_class(index, "translator", registry) is Xindu
    assert ("xindu", "Xindu", None) in MENU_CFG_AGG
    assert channel_default_params("xindu") == {
        "xindu_key": "",
        "xindu_model": "",
        "xindu_models": [],
        "xindu_protocol": "responses",
        "xindu_max_token": 8192,
    }
    monkeypatch.setattr(params, "translate_model_name", "unrelated", raising=False)
    assert translator.get_model_list(translate_type=index) == ([MODEL], MODEL)
    with pytest.raises(StopTask):
        Xindu(model_name="stale-model")
    params.xindu_key = "非ASCII密钥"
    with pytest.raises(StopTask):
        Xindu()
    params.xindu_key = ""
    with pytest.raises(StopTask):
        Xindu()


def test_catalog_normalization():
    assert xindu._model_ids(
        b'{"data":[{"id":"a/b"},{"id":"a/b"},{"id":" "},{"id":"C"},{"id":49},{},null]}'
    ) == ["a/b", "C"]
    assert xindu._model_ids(b'{"error":{"message":"no access"}}') == []
    assert xindu._model_ids(b"not-json") == []


@pytest.fixture
def transport(monkeypatch):
    if not isinstance(openai.OpenAI, type) or not isinstance(httpx.Client, type):
        pytest.skip("Requires the OpenAI SDK and HTTPX")
    calls = []
    responder = {"status": 200, "json": {}, "headers": {}, "text": None}
    orig_new_client = _openaicompat._new_http_client

    def send(request):
        assert request.headers["authorization"] == "Bearer " + KEY
        body = json.loads(request.content) if request.content else None
        calls.append((str(request.url), body))
        if responder["text"] is not None:
            return httpx.Response(
                responder["status"],
                headers=responder["headers"],
                text=responder["text"],
            )
        return httpx.Response(
            responder["status"],
            headers=responder["headers"],
            json=responder["json"],
        )

    # Exercise the real _openaicompat._new_http_client production path (including follow_redirects=False).
    monkeypatch.setattr(
        _openaicompat,
        "_new_http_client",
        lambda **kw: orig_new_client(transport=httpx.MockTransport(send), **kw),
    )
    monkeypatch.setattr(
        _openaicompat,
        "OpenAI",
        type("_NoRetryOpenAI", (openai.OpenAI,), {
            "__init__": lambda self, **kw: openai.OpenAI.__init__(self, max_retries=0, **kw)
        }),
    )
    monkeypatch.setattr(_openaicompat, "_OPENAI_CLS", _openaicompat.OpenAI)
    yield calls, responder


def translate():
    return translator.run(
        translate_type=translator.XINDU_INDEX,
        text_list=[
            {"line": i + 1, "time": TIMES[i], "text": text}
            for i, text in enumerate(["你好\n朋友", "谢谢"])
        ],
        source_code="zh-cn",
        target_code="en",
        is_test=True,
    )


def responses_body(text, status="completed"):
    return {
        "status": status,
        "output": [
            {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "output_text", "text": text}],
            }
        ],
    }


def test_responses_preserves_multiline_srt_and_model(transport):
    calls, responder = transport
    responder["json"] = responses_body("<TRANSLATED_TEXT>" + SRT + "</TRANSLATED_TEXT>")
    result = translate()
    (url, body), = calls
    assert url == "https://xindu.xyz/v1/responses"
    assert body["model"] == MODEL and body["max_output_tokens"] == 2048
    assert "你好\n朋友" in body["input"] and "messages" not in body
    assert "temperature" not in body
    assert [cue["line"] for cue in result] == [1, 2]
    assert [cue["time"] for cue in result] == TIMES
    assert [cue["text"] for cue in result] == ["Hello\nthere", "Thanks"]


def test_chat_uses_text_mode_and_preserves_indices(transport, monkeypatch):
    calls, responder = transport
    monkeypatch.setattr(settings, "aisendsrt", False)
    params.xindu_protocol = "chat"
    responder["json"] = {
        "choices": [
            {
                "message": {"role": "assistant", "content": "[0] Hello there\n[1] Thanks"},
                "finish_reason": "stop",
            }
        ]
    }
    assert [cue["text"] for cue in translate()] == ["Hello there", "Thanks"]
    (url, body), = calls
    assert url == "https://xindu.xyz/v1/chat/completions"
    assert "[0] 你好 朋友" in body["messages"][1]["content"]
    assert body["max_tokens"] == 2048 and "input" not in body


@pytest.mark.parametrize(
    "status,answer",
    [
        ("incomplete", SRT),
        ("completed", SRT.split("\n\n")[0]),
        ("completed", SRT.replace("\n2\n", "\n1\n")),
        ("completed", SRT.replace("03,010", "02,010")),
        ("completed", SRT.replace("Thanks", "   ")),
        ("completed", "Hello there\nThanks"),
    ],
)
def test_no_cache_or_protocol_fallback_on_partial_or_corrupted_srt(
    transport, tmp_path, status, answer
):
    calls, responder = transport
    responder["json"] = responses_body(answer, status)
    with pytest.raises(StopTask):
        translate()
    assert len(calls) == 1
    assert not list((tmp_path / "translate_cache").iterdir())


def test_gpt_chat_does_not_cache_length_limited_output(transport, tmp_path):
    calls, responder = transport
    params.xindu_protocol = "chat"
    params.xindu_models = ["test/gpt-example"]
    params.xindu_model = "test/gpt-example"
    responder["json"] = {
        "choices": [
            {"message": {"role": "assistant", "content": SRT}, "finish_reason": "length"}
        ]
    }
    with pytest.raises(StopTask):
        translate()
    (_, body), = calls
    assert body["max_completion_tokens"] == 2048 and "max_tokens" not in body
    assert not list((tmp_path / "translate_cache").iterdir())


def test_refuses_307_redirect_without_replaying_bearer_key(transport):
    calls, responder = transport
    responder["status"] = 307
    responder["headers"] = {"Location": "https://redirect-target.invalid/v1/responses"}
    responder["text"] = "Temporary Redirect"
    with pytest.raises(StopTask) as error:
        translate()
    assert len(calls) == 1
    assert calls[0][0] == "https://xindu.xyz/v1/responses"
    assert KEY not in str(error.value)


@pytest.mark.parametrize(
    "http_status,payload",
    [
        (401, {"code": "API_KEY_REQUIRED", "message": "secret " + KEY}),
        (402, {"error": {"code": "INSUFFICIENT_QUOTA", "message": "balance exhausted for " + KEY}}),
        (403, {"error": {"message": "group denied " + KEY}}),
        (404, {"code": "MODEL_NOT_FOUND", "message": "unknown model " + KEY}),
        (422, {"detail": "invalid payload " + KEY}),
    ],
)
def test_permanent_failure_does_not_echo_key_or_retry(transport, http_status, payload):
    calls, responder = transport
    responder["status"] = http_status
    responder["json"] = payload
    with pytest.raises(StopTask) as error:
        translate()
    assert KEY not in str(error.value)
    assert KEY not in "".join(traceback.format_exception(error.value))
    assert len(calls) == 1


def test_html_502_gateway_error_surfaces_clean_diagnostic_without_key_leak(transport):
    calls, responder = transport
    responder["status"] = 502
    responder["text"] = (
        f"<!DOCTYPE html><html><head><title>502 Bad Gateway</title></head>"
        f"<body> upstream rejected {KEY} </body></html>"
    )
    with pytest.raises(openai.APIStatusError) as error:
        translate()
    assert len(calls) == 2
    formatted = get_msg_from_except(error.value)
    assert "502 Bad Gateway" in formatted
    assert "<html>" not in formatted
    assert KEY not in formatted
    assert KEY not in "".join(traceback.format_exception(error.value))
    assert KEY not in repr(Xindu())
    assert KEY not in redact("xindu_key=" + KEY)


def test_shared_srt_integrity_and_self_healing_cache_for_generic_channels(
    monkeypatch, tmp_path
):
    """Verify vendor-neutral SRT integrity validation & multi-batch cue numbering on generic channels."""
    monkeypatch.setattr(params, "localllm_api", "http://127.0.0.1:8000/v1")
    monkeypatch.setattr(settings, "aitrans_thread", 1)
    monkeypatch.setattr(LocalLLM, "_set_proxy", lambda *a, **kw: None)

    cues = [
        {"line": 10, "time": TIMES[0], "text": "第一句"},
        {"line": 11, "time": TIMES[1], "text": "第二句"},
    ]

    # 1. Corrupted timestamp or plain-text fallback is rejected before writing cache.
    bad_reply = MagicMock(
        choices=[MagicMock(finish_reason="stop", message=MagicMock(content="plain prose without timestamps"))]
    )
    monkeypatch.setattr(LocalLLM, "_create_completion", lambda self, kw: bad_reply)
    with pytest.raises(TranslateSrtError):
        translator.run(
            translate_type=translator.LOCALLLM_INDEX,
            text_list=[c.copy() for c in cues],
            source_code="zh-cn",
            target_code="en",
            is_test=False,
        )
    assert not list((tmp_path / "translate_cache").iterdir())

    # 2. Truncated finish_reason="length" stops immediately without caching.
    truncated_reply = MagicMock(
        choices=[
            MagicMock(
                finish_reason="length",
                message=MagicMock(content=f"10\n{TIMES[0]}\nFirst"),
            )
        ]
    )
    monkeypatch.setattr(LocalLLM, "_create_completion", lambda self, kw: truncated_reply)
    with pytest.raises(StopTask, match="finish_reason=length"):
        translator.run(
            translate_type=translator.LOCALLLM_INDEX,
            text_list=[c.copy() for c in cues],
            source_code="zh-cn",
            target_code="en",
            is_test=False,
        )
    assert not list((tmp_path / "translate_cache").iterdir())

    # 3. Valid multi-batch SRT preserves original cue line numbers (10, 11) and caches cleanly.
    valid_replies = iter([
        f"```srt\n10\n{TIMES[0]}\nFirst line\n```",
        f"11\n{TIMES[1]}\nSecond line",
    ])
    monkeypatch.setattr(
        LocalLLM,
        "_create_completion",
        lambda self, kw: MagicMock(
            choices=[MagicMock(finish_reason="stop", message=MagicMock(content=next(valid_replies)))]
        ),
    )
    translated = translator.run(
        translate_type=translator.LOCALLLM_INDEX,
        text_list=[c.copy() for c in cues],
        source_code="zh-cn",
        target_code="en",
        is_test=False,
    )
    assert [(c["line"], c["time"], c["text"]) for c in translated] == [
        (10, TIMES[0], "First line"),
        (11, TIMES[1], "Second line"),
    ]
    assert len(list((tmp_path / "translate_cache").iterdir())) == 2


def test_refresh_does_not_mix_keys_or_choose_paid_model(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    QtNetwork = pytest.importorskip("PySide6.QtNetwork")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    errors = []
    monkeypatch.setattr(xindu, "show_error", errors.append)
    manager = MagicMock()
    monkeypatch.setattr(QtNetwork, "QNetworkAccessManager", lambda parent: manager)
    win = xindu.openwin()
    reply = manager.get.return_value
    win.refresh.click()
    request = manager.get.call_args.args[0]
    assert request.url().toString() == "https://xindu.xyz/v1/models"
    assert bytes(request.rawHeader("Authorization")) == b"Bearer " + KEY.encode()
    assert (
        request.attribute(QtNetwork.QNetworkRequest.Attribute.RedirectPolicyAttribute)
        == QtNetwork.QNetworkRequest.RedirectPolicy.ManualRedirectPolicy
    )
    on_models = manager.finished.connect.call_args.args[0]
    win.key.setText("another-key")
    reply.abort.assert_called_once()
    on_models(reply)
    assert win.model.count() == 0
    manager.get.return_value = current = MagicMock()
    current.attribute.return_value = 200
    current.readAll.return_value = b'{"data":[{"id":"a/b"},{"id":"test"}]}'
    win.refresh.click()
    on_models(current)
    assert win.model.count() == 2 and not win.model.currentText()
    manager.get.return_value = rejected = MagicMock()
    rejected.attribute.return_value = 403
    win.refresh.click()
    on_models(rejected)
    assert len(errors) == 1
    assert not rejected.readAll.called
    win.key.setText("manual-model-key")
    win.model.setCurrentText("manual/id")
    win.save.click()
    assert params.xindu_models == ["manual/id"]
    win.update_ui()
    manager.get.return_value = current
    win.refresh.click()
    on_models(current)
    win.model.setCurrentText("a/b")
    win.save.click()
    assert params.xindu_model == "a/b" and params.xindu_models == ["a/b", "test"]
    win.update_ui()
    win.key.clear()
    win.save.click()
    assert not params.xindu_models and not params.xindu_key
    win.deleteLater()
    app.processEvents()


def test_saved_catalog_only_refreshes_active_channel(monkeypatch):
    from videotrans.mainwin._actions_task import WinActionTaskMixin

    action = WinActionTaskMixin()
    action.main = MagicMock()
    action.main.translate_type.currentIndex.return_value = translator.XINDU_INDEX
    subtitle = MagicMock()
    subtitle.fanyi_translate_type.currentIndex.return_value = translator.GOOGLE_INDEX
    monkeypatch.setitem(app_cfg.child_forms, "fn_fanyisrt", subtitle)
    message = {"type": "refresh_translation_models", "text": str(translator.XINDU_INDEX)}
    action.update_data(d=message)
    action.main.translate_model_name.setCurrentText.assert_called_once_with(MODEL)
    subtitle.translate_model_name.clear.assert_not_called()
    subtitle.fanyi_translate_type.currentIndex.return_value = translator.XINDU_INDEX
    params.xindu_model = ""
    action.update_data(d=message)
    subtitle.translate_model_name.addItems.assert_called_once_with([MODEL])
    subtitle.translate_model_name.setCurrentIndex.assert_called_once_with(-1)
