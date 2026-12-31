from types import SimpleNamespace

import pytest

from videotrans import translator
from videotrans.configure.config import app_cfg, params, settings
from videotrans.configure.excepts import StopTask
from videotrans.task.taskcfg import SrtItem
from videotrans.translator import _base
from videotrans.translator._camb import CambTranslator
from videotrans.translator._localllm import LocalLLM

# six subtitle lines, two per request: three requests for a translation
LINES = [f"line {i}" for i in range(1, 7)]
TRANSLATION = [f"LINE {i}" for i in range(1, 7)]

SEND_SRT = pytest.mark.parametrize(
    "send_srt", [True, False], ids=["send-srt", "by-lines"]
)


def _items(lines):
    return [
        SrtItem(
            text=text,
            line=i + 1,
            time=f"00:00:{2 * i + 1:02},000 --> 00:00:{2 * i + 2:02},000",
        )
        for i, text in enumerate(lines)
    ]


@pytest.fixture
def translate(monkeypatch, tmp_path):
    """Translates LINES with the LocalLLM channel, whose API upper-cases each
    batch, and returns the translated texts and the number of requests sent."""
    # print progress messages instead of sending them to the GUI
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    # the translation cache, kept for the whole test as tmp/translate_cache
    # is kept between runs of the app
    monkeypatch.setattr(_base, "TEMP_ROOT", tmp_path.as_posix())
    # the channel needs an API URL, though no request is sent
    monkeypatch.setattr(params, "localllm_api", "http://127.0.0.1:8000/v1")
    monkeypatch.setattr(settings, "trans_thread", 2)
    monkeypatch.setattr(settings, "aitrans_thread", 2)

    def run(send_srt, fail_at=None, lines=LINES, legacy_cache=None):
        sent = []

        def complete(self, kwargs):
            sent.append(kwargs)
            if len(sent) == fail_at:
                # as when the account runs out of balance
                raise StopTask("Insufficient balance")
            # the batch is in the prompt's last <INPUT> block
            prompt = kwargs["messages"][-1]["content"]
            batch = prompt.rsplit("<INPUT>", 1)[1].split("</INPUT>", 1)[0]
            translated = batch.strip().upper()
            context = prompt.split("<CONTEXT>", 1)[-1].split("</CONTEXT>", 1)[0]
            if "edited cue" in context:
                translated = translated.replace("LINE 3", "LINE 3 (EDITED CONTEXT)")
            message = SimpleNamespace(content=translated)
            return SimpleNamespace(choices=[SimpleNamespace(message=message)])

        monkeypatch.setattr(LocalLLM, "_create_completion", complete)
        # the "Send SRT" setting
        monkeypatch.setattr(settings, "aisendsrt", send_srt)
        channel = LocalLLM(
            text_list=_items(lines),
            translate_type=translator.LOCALLLM_INDEX,
            source_code="en",
            target_code="French",
            wait_sec=0,
        )
        if legacy_cache is not None:
            channel._set_cache(*legacy_cache)
        result = channel.run()
        return [it["text"] for it in result], len(sent)

    return run


@SEND_SRT
def test_retry_sends_only_the_batches_not_translated_yet(translate, send_srt):
    # the third request fails, after two batches were translated
    with pytest.raises(StopTask):
        translate(send_srt, fail_at=3)
    # Start again: the first two batches come from the translation cache
    assert translate(send_srt) == (TRANSLATION, 1)


@SEND_SRT
def test_same_subtitles_again_send_no_request(translate, send_srt):
    assert translate(send_srt) == (TRANSLATION, 3)
    assert translate(send_srt) == (TRANSLATION, 0)


def test_full_transcript_context_is_part_of_the_cache_key(translate, monkeypatch):
    monkeypatch.setattr(settings, "aitrans_context", False)
    assert translate(True) == (TRANSLATION, 3)
    # "Include Full Transcript Context in AI Translation" changes the SRT
    # prompt, so batches cached without it are translated again
    monkeypatch.setattr(settings, "aitrans_context", True)
    assert translate(True) == (TRANSLATION, 3)
    assert translate(True) == (TRANSLATION, 0)


@SEND_SRT
@pytest.mark.parametrize("edited_index", [1, 4], ids=["previous-cue", "next-cue"])
def test_editing_a_neighbour_retranslates_the_batch(translate, send_srt, edited_index):
    assert translate(send_srt) == (TRANSLATION, 3)
    edited = LINES.copy()
    edited[edited_index] = "edited cue"
    expected = [line.upper() for line in edited]
    expected[2] = "LINE 3 (EDITED CONTEXT)"

    assert translate(send_srt, lines=edited) == (expected, 2)
    assert translate(send_srt, lines=edited) == (expected, 0)


@SEND_SRT
def test_batch_without_neighbours_skips_legacy_cache(translate, send_srt):
    lines = ["line 1"]
    # Before the upgrade, only the batch went into the cache key.
    if send_srt:
        batch = "1\n00:00:01,000 --> 00:00:02,000\nline 1"
        stale = batch.replace("line 1", "STALE TRANSLATION")
    else:
        batch = lines
        stale = "[0] STALE TRANSLATION"

    assert translate(send_srt, lines=lines, legacy_cache=(batch, stale)) == (["LINE 1"], 1)
    assert translate(send_srt, lines=lines) == (["LINE 1"], 0)


@SEND_SRT
def test_channel_without_context_reuses_unchanged_batches(monkeypatch, tmp_path, send_srt):
    monkeypatch.setattr(_base, "TEMP_ROOT", tmp_path.as_posix())
    monkeypatch.setattr(settings, "trans_thread", 2)
    monkeypatch.setattr(settings, "aitrans_thread", 2)
    monkeypatch.setattr(settings, "aisendsrt", send_srt)
    sent = []

    def translate_batch(self, data, prev_text=None, next_text=None):
        sent.append(data)
        return data.upper()

    monkeypatch.setattr(CambTranslator, "_item_task", translate_batch)

    def run(lines):
        return CambTranslator(
            text_list=_items(lines), translate_type=translator.CAMB_INDEX, wait_sec=0
        ).run()

    assert [it["text"] for it in run(LINES)] == TRANSLATION
    assert len(sent) == 3
    edited = LINES.copy()
    edited[1] = "edited cue"
    assert [it["text"] for it in run(edited)] == [line.upper() for line in edited]
    assert len(sent) == 4
