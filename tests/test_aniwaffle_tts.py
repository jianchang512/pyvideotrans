import json
from http.client import RemoteDisconnected
from pathlib import Path

import pytest
import requests
from urllib3.exceptions import MaxRetryError, NewConnectionError, ProxyError

from videotrans import tts
from videotrans.configure._default_params import channel_default_params
from videotrans.configure.excepts import StopRetry, StopTask
from videotrans.tts import _aniwaffle
from videotrans.util import help_role

KEY = "awp_test"


class Answers:
    """Stands in for requests.post: gives the answers one after another and keeps the requests."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.sent = []

    def __call__(self, url, **kwargs):
        self.sent.append({"url": url, **kwargs})
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        status, headers, body = answer
        response = requests.Response()
        response.status_code = status
        response.headers.update(headers)
        response._content = body if isinstance(body, bytes) else json.dumps(body).encode()
        response.request = requests.Request("POST", url, headers=kwargs["headers"]).prepare()
        return response

    def idempotency_keys(self):
        return [it["headers"]["Idempotency-Key"] for it in self.sent]


WARNING = "may already have been charged"
LOST = requests.ConnectionError("lost")
NO_NETWORK = NewConnectionError(None, "no network")
UNREACHABLE = requests.ConnectionError(MaxRetryError(None, "/", NO_NETWORK))
# urllib3 reports both as an error of the proxy
LOST_BEHIND_PROXY = requests.exceptions.ProxyError(MaxRetryError(None, "/", ProxyError("proxy", RemoteDisconnected())))
PROXY_UNREACHABLE = requests.exceptions.ProxyError(MaxRetryError(None, "/", ProxyError("proxy", NO_NETWORK)))
AUDIO = (200, {"Content-Type": "audio/wav"}, b"RIFF")


def error(status, code, detail, **headers):
    return status, {"Content-Type": "application/json", **headers}, {"code": code, "detail": detail}


@pytest.fixture
def dub(monkeypatch, tmp_path):
    """Dub one line against the given answers. Gives back the requests and the seconds waited."""
    monkeypatch.setitem(_aniwaffle.params, "aniwaffle_key", KEY)
    monkeypatch.setitem(_aniwaffle.params, "aniwaffle_tts_model", "waffle:0.1-flash-preview")
    monkeypatch.setitem(_aniwaffle.settings, "retry_nums", 2)
    waited = []
    monkeypatch.setattr(_aniwaffle.time, "sleep", waited.append)
    monkeypatch.setattr(_aniwaffle.AniwaffleTTS, "convert_to_wav", staticmethod(lambda src, dst: bool(Path(dst).write_bytes(Path(src).read_bytes()))))

    def run(answers, *texts, whole_task=False):
        monkeypatch.setattr(_aniwaffle.requests, "post", answers)
        lines = [{"text": text, "role": "Kohana", "filename": str(tmp_path / f"{i}.wav")} for i, text in enumerate(texts or ["Hello"])]
        channel = _aniwaffle.AniwaffleTTS(queue_tts=lines, tts_type=tts.ANIWAFFLE_TTS, language="en", wait_sec=0, dub_nums=1)
        if whole_task:
            channel.run()
        else:
            channel._run(channel.queue_tts[0])
            assert Path(lines[0]["filename"]).read_bytes() == AUDIO[2]
        return sum(waited)

    return run


def test_channel():
    provider = tts.ID_NAME_DICT[tts.ANIWAFFLE_TTS]
    assert (provider.name, provider.key_name, provider.win) == ("Aniwaffle", "aniwaffle_key", "aniwaffle")
    # The model is part of the dubbing cache key
    assert tts.TTS_MODEL_PARAMS[tts.ANIWAFFLE_TTS] in channel_default_params("aniwaffle")
    assert help_role.role_menu(tts.ANIWAFFLE_TTS)[:4] == ["No", "Kohana", "Miharu", "Shiho"]
    assert tts.is_allow_lang(langcode="ja", tts_type=tts.ANIWAFFLE_TTS) is True
    assert tts.is_allow_lang(langcode="zh-cn", tts_type=tts.ANIWAFFLE_TTS) is not True


def test_request(dub, monkeypatch):
    monkeypatch.setattr(_aniwaffle, "VERSION", "v4.21")
    answers = Answers(AUDIO)
    dub(answers, r"<happy>Hi</happy> [laughing] [Music] 3 < 5 \[a]")
    sent = answers.sent[0]
    assert sent["allow_redirects"] is False
    assert sent["url"] == "https://aniwaffle.com/v1/audio/speech"
    assert sent["headers"]["X-Aniwaffle-Client"] == "pyvideotrans/4.21"
    assert sent["json"] == {
        "model": "waffle:0.1-flash-preview",
        "voice": "builtin_voice_068",
        "input": r"<happy>Hi</happy> [laughing] \[Music] 3 \< 5 \[a]",
        "response_format": "wav",
    }


def test_waits_for_a_free_slot_and_repeats_with_the_same_key(dub):
    busy = error(429, "rate_limited", "busy", **{"Retry-After": "7"})
    answers = Answers(busy, busy, busy, LOST, AUDIO)
    assert dub(answers) == 7 * 3 + 2
    assert len(set(answers.idempotency_keys())) == 1


def test_gives_up_when_no_slot_gets_free(dub, monkeypatch):
    monkeypatch.setattr(_aniwaffle, "MAX_WAIT", 5)
    with pytest.raises(StopTask, match="busy") as e:
        dub(Answers(error(429, "rate_limited", "busy", **{"Retry-After": "7"})))
    assert WARNING not in str(e.value)


def test_waits_for_a_line_that_is_still_being_made(dub):
    running = error(409, "idempotency_in_progress", "still running", **{"Retry-After": "9"})
    answers = Answers(LOST, running, running, AUDIO)
    assert dub(answers) == 2 + 9 * 2
    assert len(set(answers.idempotency_keys())) == 1


def test_warns_when_a_lost_answer_never_arrives(dub, monkeypatch):
    monkeypatch.setattr(_aniwaffle, "MAX_WAIT", 5)
    running = error(409, "idempotency_in_progress", "still running", **{"Retry-After": "9"})
    with pytest.raises(StopTask, match=f"(?s)still running.*{WARNING}"):
        dub(Answers(LOST, running))


@pytest.mark.parametrize("answers, warned", [
    ((LOST, LOST), True),
    ((requests.ReadTimeout("slow"), UNREACHABLE), True),
    ((LOST, error(402, "insufficient_credit", "empty")), True),
    ((error(500, "provider_error", "failed"), error(402, "insufficient_credit", "empty")), True),
    ((LOST_BEHIND_PROXY, LOST_BEHIND_PROXY), True),
    ((UNREACHABLE, UNREACHABLE), False),
    ((PROXY_UNREACHABLE, PROXY_UNREACHABLE), False),
    ((UNREACHABLE, error(402, "insufficient_credit", "empty")), False),
])
def test_warns_only_if_the_line_may_have_been_charged(dub, answers, warned):
    with pytest.raises(StopTask) as e:
        dub(Answers(*answers))
    assert (WARNING in str(e.value)) is warned


def test_a_server_error_fails_only_its_line(dub, tmp_path):
    down = error(503, "dependency_unavailable", "down", **{"Retry-After": "3"})
    answers = Answers(down, down, AUDIO)
    assert dub(answers, "first line", "second", whole_task=True) == 3
    keys = answers.idempotency_keys()
    # Each line has its own key
    assert keys[0] == keys[1] != keys[2]
    assert [it.name for it in tmp_path.glob("?.wav")] == ["1.wav"]


def test_a_failed_conversion_stops_the_task(dub, monkeypatch, tmp_path):
    def convert(src, dst):
        Path(dst).write_bytes(b"half")
        return False

    monkeypatch.setattr(_aniwaffle.AniwaffleTTS, "convert_to_wav", staticmethod(convert))
    answers = Answers(AUDIO, AUDIO)
    with pytest.raises(StopTask, match=f"(?s)Cannot save.*{WARNING}"):
        dub(answers, "first line", "second", whole_task=True)
    assert len(answers.sent) == 1 and not (tmp_path / "0.wav").exists()


def test_a_failed_generation_is_not_sent_as_a_new_request(dub):
    answers = Answers(error(500, "provider_error", "failed"), error(410, "idempotency_result_unavailable", "gone"))
    with pytest.raises(StopRetry, match=f"(?s)provider_error: failed.*{WARNING}"):
        dub(answers)
    assert len(set(answers.idempotency_keys())) == 1


@pytest.mark.parametrize("answer, message", [
    (error(402, "insufficient_credit", f"Too long {KEY}"), r"HTTP 402 insufficient_credit: Too long \*\*\*"),
    ((200, {"Content-Type": "text/html"}, b"<html>"), "HTTP 200"),
    (requests.ConnectionError("no network"), "no network"),
])
def test_stops_the_task_with_the_reason(dub, monkeypatch, answer, message):
    monkeypatch.setitem(_aniwaffle.settings, "retry_nums", 1)
    with pytest.raises(StopTask, match=message) as e:
        dub(Answers(answer))
    assert KEY not in str(e.value)


@pytest.mark.parametrize("key", ["", "awp_a b", "awp_a\nb", "awp_é"])
def test_refuses_a_malformed_key_before_the_request(dub, monkeypatch, key):
    monkeypatch.setitem(_aniwaffle.params, "aniwaffle_key", key)
    answers = Answers()
    with pytest.raises(StopTask) as e:
        dub(answers)
    assert not answers.sent and (not key or key not in str(e.value))


def test_longest_line_first():
    lines = [{"text": text, "role": "Kohana", "filename": ""} for text in ("aa", "aaaa", "a")]
    channel = _aniwaffle.AniwaffleTTS(queue_tts=lines, tts_type=tts.ANIWAFFLE_TTS, language="en")
    assert [it["text"] for it in channel.queue_tts] == ["aaaa", "aa", "a"]


def test_update_roles(monkeypatch):
    waffle = ["pcm_24000", "pcm_48000"]
    voices = [
        {"id": "1234567890", "name": "Kohana", "output_formats": waffle},
        {"id": "builtin_voice_068", "name": "Kohana", "output_formats": waffle},
        {"id": "variant_1", "name": "Other", "output_formats": ["pcm_24000"]},
    ]
    monkeypatch.setitem(_aniwaffle.params, "aniwaffle_key", KEY)
    answers = Answers((200, {}, {"voices": voices}))
    monkeypatch.setattr(_aniwaffle.requests, "get", answers)
    saved = {}
    monkeypatch.setattr(_aniwaffle, "save_aniwaffle_rolelist", saved.update)
    _aniwaffle.update_roles()
    assert saved == {"Kohana": "builtin_voice_068", "Kohana (12345678)": "1234567890"}
    assert answers.sent[0]["allow_redirects"] is False

    # An answer without a usable voice keeps the old list
    monkeypatch.setattr(_aniwaffle.requests, "get", Answers((200, {}, {"voices": voices[2:]})))
    saved.clear()
    with pytest.raises(StopTask):
        _aniwaffle.update_roles()
    assert not saved
