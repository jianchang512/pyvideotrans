import pytest

from videotrans.configure.config import app_cfg, params
from videotrans.task.taskcfg import SrtItem
from videotrans.translator import _base, _deepl
from videotrans.translator._deepl import DeepL


@pytest.fixture
def translate(monkeypatch, tmp_path):
    """Translate one batch; the fake DeepL result names the glossary and source language it was sent."""
    monkeypatch.setattr(app_cfg, "exit_soft", False)
    monkeypatch.setattr(_base, "TEMP_ROOT", tmp_path.as_posix())
    monkeypatch.setattr(_deepl, "TEMP_ROOT", tmp_path.as_posix())
    monkeypatch.setattr(params, "deepl_key", "dummy-key")
    monkeypatch.setattr(params, "deepl_api", "")
    monkeypatch.setattr(DeepL, "_set_proxy", lambda *args, **kwargs: None)
    monkeypatch.setattr(DeepL, "signal", lambda *args, **kwargs: None)
    calls = []

    class Translator:
        def __init__(self, *args, **kwargs):
            pass

        def translate_text(self, text, *, source_lang, target_lang, glossary):
            calls.append((source_lang, glossary))
            return type("Result", (), {"text": f"{glossary} {source_lang}"})()

    monkeypatch.setattr(_deepl.deepl, "Translator", Translator)

    def run(glossary, source_code="en", detected=None):
        monkeypatch.setattr(params, "deepl_gid", glossary)
        if detected:
            (tmp_path / "detect_language_source_job-1.txt").write_text(detected, encoding="utf-8")
        translator = DeepL(
            text_list=[SrtItem(text="Software", line=1)],
            source_code=source_code,
            target_code="de",
            uuid="job-1",
            wait_sec=0,
        )
        return [cue["text"] for cue in translator.run()]

    run.calls = calls
    return run


def test_changing_the_glossary_requests_a_new_translation(translate):
    assert translate("g1") == ["g1 EN"]
    assert translate("g2") == ["g2 EN"]
    assert translate("") == ["None EN"]
    assert translate.calls == [("EN", "g1"), ("EN", "g2"), ("EN", None)]


@pytest.mark.parametrize("glossary, same_glossary", [("g1", " g1 "), ("", None)])
def test_the_same_glossary_reuses_the_cache(translate, glossary, same_glossary):
    assert translate(glossary) == translate(same_glossary)
    assert len(translate.calls) == 1


def test_automatic_source_reuses_the_cache_without_the_detection_file(translate, tmp_path):
    assert translate("g1", "auto", "en") == ["g1 EN"]
    (tmp_path / "detect_language_source_job-1.txt").unlink()
    assert translate("g1", "auto") == ["g1 EN"]
    assert len(translate.calls) == 1


def test_glossary_changed_during_a_request_is_not_cached_for_the_new_one(translate, monkeypatch):
    fake_request = _deepl.deepl.Translator.translate_text

    def change_setting_then_translate(self, text, **kwargs):
        monkeypatch.setattr(params, "deepl_gid", "g2")
        return fake_request(self, text, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(_deepl.deepl.Translator, "translate_text", change_setting_then_translate)
        assert translate("g1") == ["g1 EN"]
    assert translate("g2") == ["g2 EN"]


def test_cache_key_without_a_glossary_is_unchanged(monkeypatch):
    monkeypatch.setattr(params, "deepl_gid", " ")
    translator = DeepL(source_code="en", target_code="de")
    assert translator._get_key(["Software"]) == _base.BaseTrans._get_key(translator, ["Software"])
