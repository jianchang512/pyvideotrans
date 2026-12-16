from videotrans.task.taskcfg import SrtItem
from videotrans.translator import _base
from videotrans.translator._base import BaseTrans


def _translator(monkeypatch, tmp_path):
    monkeypatch.setattr(_base, "TEMP_ROOT", tmp_path.as_posix())
    return BaseTrans(
        ainame="mock",
        text_list=[SrtItem(text="Hello", line=1)],
        source_code="en",
        target_code="French",
    )


def test_effective_prompt_is_part_of_cache_key(monkeypatch, tmp_path):
    translator = _translator(monkeypatch, tmp_path)
    monkeypatch.setattr(_base, "get_prompt", lambda **kwargs: "First prompt")
    first_key = translator._get_key(["Hello"])

    monkeypatch.setattr(_base, "get_prompt", lambda **kwargs: "Updated prompt")

    assert translator._get_key(["Hello"]) != first_key


def test_prompt_change_does_not_reuse_cached_translation(monkeypatch, tmp_path):
    translator = _translator(monkeypatch, tmp_path)
    monkeypatch.setattr(_base, "get_prompt", lambda **kwargs: "First prompt")
    translator._set_cache(["Hello"], "Bonjour")
    assert translator._get_cache(["Hello"]) == "Bonjour"

    monkeypatch.setattr(_base, "get_prompt", lambda **kwargs: "Updated prompt")

    assert translator._get_cache(["Hello"]) is None
