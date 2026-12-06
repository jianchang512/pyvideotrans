import json
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest

from videotrans.util import help_role


@pytest.fixture(autouse=True)
def clear_elevenlabs_role_cache():
    help_role.get_elevenlabs_role.cache_clear()
    yield
    help_role.get_elevenlabs_role.cache_clear()


def test_update_elevenlabs_role_refreshes_cached_names(tmp_path, monkeypatch):
    jsonfile = tmp_path / "videotrans/voicejson/elevenlabs.json"
    jsonfile.parent.mkdir(parents=True)
    jsonfile.write_text(
        json.dumps({"Old Voice": {"name": "Old Voice", "voice_id": "old-id"}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(help_role, "ROOT_DIR", str(tmp_path))
    monkeypatch.setitem(help_role.params, "elevenlabstts_key", "test-key")
    assert help_role.get_elevenlabs_role() == ["No", "Old Voice"]

    voices = [
        SimpleNamespace(name="New Voice", voice_id="new-id"),
        SimpleNamespace(name="Another Voice", voice_id="another-id"),
    ]
    client = SimpleNamespace(voices=SimpleNamespace(
        get_all=Mock(return_value=SimpleNamespace(voices=voices)),
    ))
    elevenlabs = ModuleType("elevenlabs")
    elevenlabs.ElevenLabs = Mock(return_value=client)
    monkeypatch.setitem(sys.modules, "elevenlabs", elevenlabs)

    help_role.update_elevenlabs_role()

    elevenlabs.ElevenLabs.assert_called_once_with(api_key="test-key")
    assert help_role.get_elevenlabs_role() == ["No", "New Voice", "Another Voice"]
