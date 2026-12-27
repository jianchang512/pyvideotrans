import random
import sys
from types import ModuleType

import pytest
from google import genai


class ClientCreated(Exception):
    """Stop at client construction before making a request."""


def _forget_recognition_module():
    module = sys.modules.pop("videotrans.recognition._gemini", None)
    package = sys.modules.get("videotrans.recognition")
    if module is not None and getattr(package, "_gemini", None) is module:
        delattr(package, "_gemini")


@pytest.mark.parametrize("channel", ["tts", "translation", "recognition"])
@pytest.mark.parametrize(
    ("setting", "expected"),
    [("k1,,k2", "k2"), ("k1,", "k1"), (" k1 ,, k2 ", "k2")],
)
def test_gemini_client_receives_clean_key(monkeypatch, request, channel, setting, expected):
    from videotrans.configure.config import params

    received = []

    def record_client(*, api_key, **kwargs):
        received.append(api_key)
        raise ClientCreated

    monkeypatch.setattr(params, "gemini_key", setting)
    # The second raw field is blank in each case, so main sends an empty key.
    monkeypatch.setattr(random, "randint", lambda first, last: 1)
    monkeypatch.setattr(random, "choice", lambda keys: keys[-1])
    monkeypatch.setattr(genai, "Client", record_client)

    with pytest.raises(ClientCreated):
        if channel == "tts":
            from videotrans.tts._geminitts import GEMINITTS

            tts = GEMINITTS.__new__(GEMINITTS)
            tts.proxy_str = ""
            tts.generate_tts_segment("text", "voice", "model", "unused.wav")
        elif channel == "translation":
            from videotrans.translator._gemini import Gemini

            translator = Gemini.__new__(Gemini)
            translator.proxy_str = ""
            translator._exit = lambda: False
            Gemini._item_task.__wrapped__(translator, "text")
        else:
            # Recognition imports VAD, which this client-construction test never runs.
            if "videotrans.process.vad" not in sys.modules:
                vad = ModuleType("videotrans.process.vad")
                vad.get_speech_timestamp_silero = lambda *args, **kwargs: None
                monkeypatch.setitem(sys.modules, vad.__name__, vad)
                # Do not leave a recognition module bound to the stub for later tests.
                if "videotrans.recognition._gemini" not in sys.modules:
                    request.addfinalizer(_forget_recognition_module)

            from videotrans.recognition._gemini import GeminiRecogn

            recognizer = GeminiRecogn.__new__(GeminiRecogn)
            recognizer.proxy_str = ""
            GeminiRecogn._req.__wrapped__(recognizer, "unused.wav")

    assert received == [expected], f"{channel} with {setting!r} sent {received!r}"


@pytest.mark.parametrize(
    ("setting", "candidates"),
    [
        ("k1, k2", ["k1", "k2"]),
        ("k1,", ["k1"]),
        (" k1 ,, k2 ", ["k1", "k2"]),
        ("k1", ["k1"]),
        ("", []),
        (" , ", []),
    ],
)
def test_choose_gemini_api_key(monkeypatch, setting, candidates):
    from videotrans.util.help_misc import choose_gemini_api_key

    def choose(keys):
        assert keys == candidates
        return keys[-1]

    monkeypatch.setattr(random, "choice", choose)
    assert choose_gemini_api_key(setting) == (candidates[-1] if candidates else "")


@pytest.mark.parametrize("setting", [None, 0, ["k1", "k2"], {"k1": "k2"}])
def test_choose_gemini_api_key_rejects_non_strings(setting):
    # Same as main: a malformed saved value is not turned into a key.
    from videotrans.util.help_misc import choose_gemini_api_key

    with pytest.raises(AttributeError):
        choose_gemini_api_key(setting)
