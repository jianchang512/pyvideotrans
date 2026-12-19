import deepl
import pytest
from tenacity import wait_none

from videotrans.configure.config import app_cfg, params
from videotrans.configure.excepts import StopTask
from videotrans.translator import _deepl
from videotrans.translator._deepl import DeepL


@pytest.fixture
def deepl_request(monkeypatch):
    requests = []

    def api_call(self, path, **kwargs):
        requests.append((path, kwargs.get("json") or kwargs.get("data")))
        return 200, "", {
            "translations": [
                {"text": "translated text", "detected_source_language": "EN"}
            ]
        }

    monkeypatch.setattr(app_cfg, "exit_soft", False)
    monkeypatch.setattr(params, "deepl_key", "dummy-key")
    monkeypatch.setattr(params, "deepl_api", "")
    monkeypatch.setattr(DeepL, "_set_proxy", lambda *args, **kwargs: None)
    monkeypatch.setattr(deepl.Translator, "_api_call", api_call)
    return requests


@pytest.mark.parametrize(
    "source_code, glossary_id, expected_source, expected_glossary",
    [
        ("auto", "", None, None),
        ("AUTO", "   ", None, None),
        ("en", None, "EN", None),
        ("en", "", "EN", None),
        ("en", "abc", "EN", "abc"),
    ],
)
def test_item_task_builds_deepl_request(
    monkeypatch,
    deepl_request,
    source_code,
    glossary_id,
    expected_source,
    expected_glossary,
):
    monkeypatch.setattr(params, "deepl_gid", glossary_id)

    translator = DeepL(source_code=source_code, target_code="de")

    assert translator._item_task("source text") == "translated text"
    assert len(deepl_request) == 1
    path, request_data = deepl_request[0]
    assert path == "v2/translate"
    assert request_data["target_lang"] == "DE"
    assert request_data["text"] == ["source text"]
    if expected_source is None:
        assert "source_lang" not in request_data
    else:
        assert request_data["source_lang"] == expected_source
    if expected_glossary is None:
        assert "glossary_id" not in request_data
    else:
        assert request_data["glossary_id"] == expected_glossary


def test_item_task_uses_detected_source_with_glossary(
    monkeypatch, tmp_path, deepl_request
):
    monkeypatch.setattr(params, "deepl_gid", "abc")
    monkeypatch.setattr(_deepl, "TEMP_ROOT", tmp_path.as_posix(), raising=False)
    (tmp_path / "detect_language_source_job-1.txt").write_text(
        "en-US\n", encoding="utf-8"
    )
    translator = DeepL(source_code="auto", target_code="de", uuid="job-1")

    assert translator._item_task("source text") == "translated text"
    assert len(deepl_request) == 1
    _, request_data = deepl_request[0]
    assert request_data["source_lang"] == "EN"
    assert request_data["glossary_id"] == "abc"


def test_item_task_ignores_detected_source_without_glossary(
    monkeypatch, tmp_path, deepl_request
):
    monkeypatch.setattr(params, "deepl_gid", "")
    monkeypatch.setattr(_deepl, "TEMP_ROOT", tmp_path.as_posix(), raising=False)
    (tmp_path / "detect_language_source_job-1.txt").write_text(
        "en-US\n", encoding="utf-8"
    )
    translator = DeepL(source_code="auto", target_code="de", uuid="job-1")

    assert translator._item_task("source text") == "translated text"
    assert len(deepl_request) == 1
    _, request_data = deepl_request[0]
    assert "source_lang" not in request_data
    assert "glossary_id" not in request_data


def test_item_task_rejects_glossary_without_detected_source_without_retry(
    monkeypatch, tmp_path, deepl_request
):
    attempts = 0

    def track_exit(self):
        nonlocal attempts
        attempts += 1
        return False

    monkeypatch.setattr(params, "deepl_gid", "abc")
    monkeypatch.setattr(_deepl, "TEMP_ROOT", tmp_path.as_posix(), raising=False)
    monkeypatch.setattr(DeepL, "_exit", track_exit)
    monkeypatch.setattr(DeepL._item_task.retry, "wait", wait_none())
    translator = DeepL(source_code="Auto", target_code="de", uuid="job-1")

    with pytest.raises(
        StopTask,
        match="Please select a source language to use the DeepL glossary",
    ):
        translator._item_task("source text")

    assert attempts == 1
    assert deepl_request == []
