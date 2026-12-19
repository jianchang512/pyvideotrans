import builtins
import json
from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock

from tests.test_elevenlabs_default_voices import NEW_VOICES, SHIPPED_VOICES
from videotrans import winform
from videotrans.configure._app_params import AppParams
from videotrans.configure.config import ROOT_DIR, params, tr
from videotrans.util import ListenVoice, help_misc
from videotrans.util.help_role import (
    _ELEVENLABS_OLDER_SHIPPED_VOICE_IDS,
    ELEVENLABS_EXPIRING_DEFAULT_VOICE_IDS,
    elevenlabs_test_role,
)
from videotrans.winform import elevenlabs


def _load_voices():
    voice_file = Path(ROOT_DIR) / "videotrans/voicejson/elevenlabs.json"
    return json.loads(voice_file.read_text(encoding="utf-8"))


def test_expiring_ids_match_old_defaults_with_replacements():
    replacement_ids = {voice_id for _, voice_id in NEW_VOICES}
    excluded_names = {
        "Bella - Professional Bright Warm",
        "Adam - Dominant Firm",
        "Coco Li",
    }
    expected = {
        voice_id
        for name, voice_id in SHIPPED_VOICES.items()
        if name not in excluded_names
    }

    assert len(SHIPPED_VOICES) == 22
    assert len(NEW_VOICES) == 19
    assert len(expected) == 19
    assert len(replacement_ids) == 19
    assert ELEVENLABS_EXPIRING_DEFAULT_VOICE_IDS == expected


def test_shipped_voices_select_first_replacement():
    voices = _load_voices()
    role = elevenlabs_test_role(voices)
    expected = next(
        name
        for name, voice in voices.items()
        if voice["voice_id"] not in ELEVENLABS_EXPIRING_DEFAULT_VOICE_IDS
        and voice["voice_id"] not in _ELEVENLABS_OLDER_SHIPPED_VOICE_IDS
    )

    assert expected == "Darian - Warm Grounded Storyteller" == NEW_VOICES[0][0]
    assert role == expected


def test_expiring_voices_prefer_first_older_shipped_voice():
    voices = {
        name: {"name": name, "voice_id": voice_id}
        for name, voice_id in (
            list(SHIPPED_VOICES.items())[:2]
            + [("Adam - Dominant Firm", SHIPPED_VOICES["Adam - Dominant Firm"])]
        )
    }

    assert elevenlabs_test_role(voices) == "Adam - Dominant Firm"


def test_all_expiring_voices_fall_back_to_first_role():
    voices = {
        name: {"name": name, "voice_id": voice_id}
        for name, voice_id in list(SHIPPED_VOICES.items())[:2]
    }

    assert elevenlabs_test_role(voices) == next(iter(voices))


def test_empty_voices_return_none():
    assert elevenlabs_test_role({}) is None


def test_voice_without_id_is_ignored():
    voices = {
        "Missing ID": {"name": "Missing ID"},
        "Available": {"name": "Available", "voice_id": "available-id"},
    }

    assert elevenlabs_test_role(voices) == "Available"


def test_non_dict_voice_is_ignored_unless_it_is_the_only_fallback():
    voices = {"Broken": "abc", "Mine": {"voice_id": "own-id"}}

    assert elevenlabs_test_role(voices) == "Mine"
    assert elevenlabs_test_role({"Broken": "abc"}) == "Broken"


def test_voice_with_empty_id_is_ignored():
    voices = {
        "Empty ID": {"name": "Empty ID", "voice_id": ""},
        "Available": {"name": "Available", "voice_id": "available-id"},
    }

    assert elevenlabs_test_role(voices) == "Available"


def test_settings_test_queues_replacement_voice(monkeypatch):
    win = MagicMock()
    win.elevenlabstts_key.text.return_value = "test-key"
    win.elevenlabstts_model.currentText.return_value = "test-model"
    listen = MagicMock()

    monkeypatch.setitem(params, "elevenlabstts_key", "original-key")
    monkeypatch.setitem(params, "elevenlabs_tts_model", "original-model")
    monkeypatch.setattr(AppParams, "save", lambda self, data=None: None)
    monkeypatch.setattr(winform, "get_cls", lambda name: lambda: win)
    monkeypatch.setattr(ListenVoice, "ListenVoice", listen)

    elevenlabs.openwin()
    test = win.test.clicked.connect.call_args.args[0]
    test()

    queue_tts = listen.call_args.kwargs["queue_tts"]
    voices = _load_voices()
    expected = next(
        name
        for name, voice in voices.items()
        if voice["voice_id"] not in ELEVENLABS_EXPIRING_DEFAULT_VOICE_IDS
        and voice["voice_id"] not in _ELEVENLABS_OLDER_SHIPPED_VOICE_IDS
    )
    assert expected == "Darian - Warm Grounded Storyteller" == NEW_VOICES[0][0]
    assert queue_tts[0]["role"] == expected


def test_settings_test_reports_empty_voice_catalog(monkeypatch):
    win = MagicMock()
    win.elevenlabstts_key.text.return_value = "test-key"
    win.elevenlabstts_model.currentText.return_value = "test-model"
    listen = MagicMock()
    show_error = MagicMock()
    voice_file = Path(ROOT_DIR) / "videotrans/voicejson/elevenlabs.json"
    real_open = builtins.open

    def open_empty_catalog(path, *args, **kwargs):
        if Path(path) == voice_file:
            return StringIO("{}")
        return real_open(path, *args, **kwargs)

    monkeypatch.setitem(params, "elevenlabstts_key", "original-key")
    monkeypatch.setitem(params, "elevenlabs_tts_model", "original-model")
    monkeypatch.setattr(AppParams, "save", lambda self, data=None: None)
    monkeypatch.setattr(winform, "get_cls", lambda name: lambda: win)
    monkeypatch.setattr(ListenVoice, "ListenVoice", listen)
    monkeypatch.setattr(help_misc, "show_error", show_error)
    monkeypatch.setattr(builtins, "open", open_empty_catalog)

    elevenlabs.openwin()
    test = win.test.clicked.connect.call_args.args[0]
    test()

    show_error.assert_called_once_with(
        tr("No ElevenLabs voices are available to test")
    )
    listen.assert_not_called()
