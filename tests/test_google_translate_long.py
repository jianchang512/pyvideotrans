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
