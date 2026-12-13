from types import SimpleNamespace

import deepl
import pytest

from videotrans.configure.config import app_cfg, params
from videotrans.translator._deepl import DeepL


@pytest.mark.parametrize(
    "source_code, target_code, expected_source, expected_target",
    [
        ("EN-US", "ZH-HANS", "EN", "ZH-HANS"),
        ("ZH-HANS", "EN-US", "ZH", "EN-US"),
        ("JA", "PT-PT", "JA", "PT-PT"),
    ],
)
def test_item_task_calls_deepl_translate_text(
    monkeypatch, source_code, target_code, expected_source, expected_target
):
    calls = []

    def translate_text(self, text, **kwargs):
        calls.append((text, kwargs))
        return SimpleNamespace(text="translated text")

    monkeypatch.setattr(app_cfg, "exit_soft", False)
    monkeypatch.setattr(params, "deepl_key", "dummy-key")
    monkeypatch.setattr(params, "deepl_api", "")
    monkeypatch.setattr(params, "deepl_gid", "glossary-id")
    monkeypatch.setattr(DeepL, "_set_proxy", lambda *args, **kwargs: None)
    monkeypatch.setattr(deepl.Translator, "translate_text", translate_text)

    translator = DeepL(source_code=source_code, target_code=target_code)

    assert translator._item_task("  source text  ") == "translated text"
    assert calls == [
        (
            "source text",
            {
                "source_lang": expected_source,
                "target_lang": expected_target,
                "glossary": "glossary-id",
            },
        )
    ]
