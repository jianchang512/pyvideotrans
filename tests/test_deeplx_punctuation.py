"""DeepLX replies contain translated text in a JSON string, not HTML."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest

from videotrans import translator
from videotrans.configure.config import app_cfg, params, settings
from videotrans.task.taskcfg import TaskCfgSTS
from videotrans.task.translate_srt import TranslateSrt
from videotrans.translator import _base
from videotrans.util.help_srt import get_subtitle_from_srt


@pytest.fixture
def local_deeplx(monkeypatch, tmp_path):
    requests = []
    translations = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append((self.path, body))
            # Echo the batch's numeric markers and return a complete translated
            # line for every input line, without making any upstream request.
            translated = []
            for line in body["text"].splitlines():
                index, source = line.split(" ", 1)
                translated.append(f"{index} {translations[source]}")
            response = json.dumps({
                "code": 200,
                "data": "\n".join(translated),
                "source_lang": body["source_lang"],
                "target_lang": body["target_lang"],
            }).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr(params, "deeplx_api", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setattr(params, "deeplx_key", "")
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(app_cfg, "exit_soft", False)
    monkeypatch.setattr(app_cfg, "stoped_uuid_set", set())
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    monkeypatch.setattr(_base, "TEMP_ROOT", (tmp_path / "cache").as_posix())
    try:
        yield translations, requests
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


@pytest.mark.parametrize(
    "target_code, replies, expected",
    [
        ("en", ["Wait... what?", "Really?? I'm not sure.", "Next line."],
         ["Wait... what?", "Really?? I'm not sure.", "Next line."]),
        ("zh-cn", ["等等？！你说什么？", "真的吗？？", "走吧。"],
         ["等等？！你说什么？", "真的吗？？", "走吧。"]),
        ("en", ['He said "hello".', "We\u200bgo.", "Next line."],
         ['He said "hello".', "We go.", "Next line."]),
        ("en", ["Wait… what?", "Keep going", "Now."],
         ["Wait… what?", "Keep going", "Now."]),
        # The common writer removes leading/trailing ellipses as before;
        # only changing the provider parser must not change ordinary final dots.
        ("en", ["Wait...", "...go.", "Next line."],
         ["Wait", "go.", "Next line."]),
    ],
    ids=["ascii-punctuation", "cjk-punctuation", "ordinary-and-zero-width",
         "unicode-ellipsis", "edge-ellipsis"],
)
@pytest.mark.parametrize("batch_size", [1, 3])
@pytest.mark.parametrize("mode", [0, 1, 2])
def test_deeplx_preserves_response_punctuation(
    monkeypatch, tmp_path, local_deeplx, target_code, replies, expected, batch_size, mode
):
    translations, requests = local_deeplx
    source_texts = ["Une phrase.", "Une autre.", "Au revoir."]
    translations.update(zip(source_texts, replies))
    monkeypatch.setattr(settings, "trans_thread", batch_size)
    source = tmp_path / "sample.srt"
    template = "".join(
        f"{i}\n00:00:{i * 2:02},000 --> 00:00:{i * 2 + 1:02},000\n{{}}\n\n"
        for i in range(1, 4)
    )
    original = template.format(*source_texts).encode("utf-8")
    source.write_bytes(original)

    task = TranslateSrt(cfg=TaskCfgSTS(
        name=source.as_posix(),
        noextname=source.stem,
        uuid="deeplx-test",
        target_dir=tmp_path.as_posix(),
        translate_type=translator.DEEPLX_INDEX,
        source_language_code="fr",
        target_language_code=target_code,
    ))
    task.out_format = mode
    task.trans()
    if mode == 1:
        expected = [f"{dst}\n{src}" for src, dst in zip(source_texts, expected)]
    elif mode == 2:
        expected = [f"{src}\n{dst}" for src, dst in zip(source_texts, expected)]

    assert source.read_bytes() == original
    assert len(requests) == (3 if batch_size == 1 else 1)
    assert all(path == "/translate" for path, _ in requests)
    target = "EN-US" if target_code == "en" else "ZH-HANS"
    assert all(
        body["source_lang"] == "FR" and body["target_lang"] == target
        for _, body in requests
    )
    assert Path(task.cfg.target_sub).read_text(encoding="utf-8") == template.format(*expected)
    assert [cue["text"] for cue in get_subtitle_from_srt(task.cfg.target_sub)] == expected
