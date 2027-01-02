import urllib.parse

from videotrans.configure.config import settings
from videotrans.task.taskcfg import SrtItem
from videotrans.translator import _base, _google
from videotrans.translator._google import Google


class _Response:
    status_code = 200

    def __init__(self, translation):
        self.text = f'<div class="result-container">{translation}</div>'

    def raise_for_status(self):
        pass


def _requested_text(url):
    return urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["q"][0]


def test_google_recovers_partial_batches_in_a_long_subtitle_list(monkeypatch, tmp_path):
    line_count = 3400
    first_partial_line = 1000
    requests = []

    def fake_get(url, **kwargs):
        data = _requested_text(url)
        requests.append(data)
        lines = data.splitlines()
        translations = []
        for line in lines:
            if line.startswith("["):
                marker, source = line.split("] ", 1)
                translations.append(f"{marker}] 中文 {source}")
            else:
                translations.append(f"中文 {line}")

        first_source = lines[0].rsplit(" ", 1)[-1]
        if len(lines) > 1 and int(first_source) >= first_partial_line:
            translations = translations[:1]
        return _Response("\n".join(translations))

    monkeypatch.setattr(_google.requests, "get", fake_get)
    monkeypatch.setattr(_base, "TEMP_ROOT", tmp_path.as_posix())
    monkeypatch.setattr(_base.BaseTrans, "signal", lambda self, **kwargs: None)
    monkeypatch.setattr(_base.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(settings, "trans_thread", 5)
    items = [SrtItem(text=f"line {i}", line=i + 1) for i in range(line_count)]

    result = Google(
        text_list=items,
        source_code="en",
        target_code="zh-cn",
        is_test=True,
        wait_sec=0,
    ).run()

    assert [item["text"] for item in result] == [
        f"中文 line {i}" for i in range(line_count)
    ]
    assert len(requests) > line_count // 5


def test_google_reads_all_lines_separated_by_html_breaks(monkeypatch):
    monkeypatch.setattr(
        _google.requests,
        "get",
        lambda url, **kwargs: _Response("[0] 第一行<br>[1] 第二行<br/>[2] 第三行"),
    )

    result = Google(source_code="en", target_code="zh-cn")._item_task(
        "[0] first\n[1] second\n[2] third"
    )

    assert result.splitlines() == ["[0] 第一行", "[1] 第二行", "[2] 第三行"]


def _run_google_with_cache(source):
    from videotrans.translator import _runner

    return [item["text"] for item in _runner.run(
        text_list=[SrtItem(text=text, line=i + 1) for i, text in enumerate(source)],
        source_code="en",
        target_code="zh-cn",
    )]


def _google_cache(monkeypatch, tmp_path):
    from videotrans.configure.config import app_cfg
    from videotrans.translator import get_source_target_code, GOOGLE_INDEX

    monkeypatch.setattr(_base, "TEMP_ROOT", tmp_path.as_posix())
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(settings, "trans_thread", 3)
    source_code, target_code = get_source_target_code(
        show_source="en", show_target="zh-cn", translate_type=GOOGLE_INDEX,
    )
    return Google(source_code=source_code, target_code=target_code, model_name=None)


def test_google_repairs_cached_partial_batch_and_reuses_it(monkeypatch, tmp_path):
    google = _google_cache(monkeypatch, tmp_path)
    source = [f"line {i}" for i in range(6)]
    complete = "\n".join(f"[{i}] cached {i}" for i in range(3))
    google._set_cache(source[:3], complete)
    google._set_cache(source[3:], "[0] stale partial")
    partial_cache = tmp_path / "translate_cache" / f"{google._get_key(source[3:])}.txt"
    translation_requests = []
    probes = []

    def fake_get(url, **kwargs):
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        if "q" not in query:
            probes.append(url)
            return _Response("")
        data = _requested_text(url)
        translation_requests.append(data)
        if "\n" in data:
            return _Response("[0] incomplete")
        return _Response(f"中文 {data}")

    monkeypatch.setattr(_google.requests, "get", fake_get)
    first = _run_google_with_cache(source)
    repaired_cache = partial_cache.read_text(encoding="utf-8")
    requests_after_first = translation_requests.copy()
    second = _run_google_with_cache(source)

    expected = ["cached 0", "cached 1", "cached 2"] + [f"中文 {text}" for text in source[3:]]
    expected_requests = ["\n".join(f"[{i}] {t}" for i, t in enumerate(source[3:]))] + source[3:]
    assert (first, second, repaired_cache, requests_after_first, translation_requests) == (
        expected, expected, "\n".join(f"[{i}] 中文 {t}" for i, t in enumerate(source[3:])),
        expected_requests, expected_requests,
    )
    assert len(probes) == 2  # dispatcher availability probes, not translation requests
    assert google._get_cache(source[:3]) == complete


def test_google_keeps_single_line_cache_with_multiple_lines(monkeypatch, tmp_path):
    google = _google_cache(monkeypatch, tmp_path)
    google._set_cache(["single"], "[0] already translated\nextra text")

    def fake_get(url, **kwargs):
        assert "q" not in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        return _Response("")

    monkeypatch.setattr(_google.requests, "get", fake_get)
    assert _run_google_with_cache(["single"]) == ["already translated extra text"]


def test_google_cache_recovery_does_not_change_microsoft_cache(monkeypatch, tmp_path):
    from videotrans.translator import MICROSOFT_INDEX
    from videotrans.translator._microsoft import Microsoft

    monkeypatch.setattr(_base, "TEMP_ROOT", tmp_path.as_posix())
    microsoft = Microsoft(source_code="en", target_code="zh-cn", translate_type=MICROSOFT_INDEX)
    source = ["one", "two"]
    microsoft._set_cache(source, "[0] existing Microsoft translation")
    assert microsoft._get_cache(source) == "[0] existing Microsoft translation"
