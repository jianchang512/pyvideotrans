from unittest.mock import MagicMock

import pytest

from videotrans import translator
from videotrans.configure import constants
from videotrans.mainwin._actions_base_misc import WinActionBaseMiscMixin
from videotrans.util import ListenVoice


def _queued_voice(monkeypatch, *, pitch, volume, rate):
    main = MagicMock()
    main.target_language.currentText.return_value = "English"
    main.voice_role.currentText.return_value = "test-role"
    main.voice_rate.value.return_value = rate
    main.volume_rate.value.return_value = volume
    main.pitch_rate.value.return_value = pitch
    main.tts_type.currentIndex.return_value = 0
    main.tts_model.currentText.return_value = "test-model"

    worker = MagicMock()
    listen_voice = MagicMock(return_value=worker)
    monkeypatch.setattr(translator, "get_code", lambda **kwargs: "en-US")
    monkeypatch.setitem(constants.LISTEN_TEXT, "en", "Test voice preview")
    monkeypatch.setattr(ListenVoice, "ListenVoice", listen_voice)

    action = WinActionBaseMiscMixin()
    action.main = main
    action.listen_voice_fun()

    worker.start.assert_called_once_with()
    return listen_voice.call_args.kwargs["queue_tts"][0]


def test_listen_voice_formats_negative_pitch(monkeypatch):
    queued = _queued_voice(monkeypatch, pitch=-5, volume=50, rate=-10)

    assert queued["pitch"] == "-5Hz"
    assert queued["volume"] == "+50%"
    assert queued["rate"] == "-10%"


@pytest.mark.parametrize(
    ("pitch", "expected"),
    [(0, "+0Hz"), (5, "+5Hz")],
)
def test_listen_voice_formats_nonnegative_pitch(monkeypatch, pitch, expected):
    queued = _queued_voice(monkeypatch, pitch=pitch, volume=-25, rate=20)

    assert queued["pitch"] == expected
    assert queued["volume"] == "-25%"
    assert queued["rate"] == "+20%"
