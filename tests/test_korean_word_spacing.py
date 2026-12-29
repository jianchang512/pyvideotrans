import json
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from videotrans.process._stt_utils import resegment
from videotrans.process.stt_qwen import qwen3asr_fun
from videotrans.recognition import _camb
from videotrans.recognition._base import BaseRecogn

EXPECTED = '올해 매출은 3.5% 늘었고, "안녕"이라고 말했다.'


def _timed(words):
    return [{"word": word, "start": n * 0.1, "end": (n + 1) * 0.1} for n, word in enumerate(words)]


@pytest.mark.parametrize("words", [
    # Whisper: a leading space on each word, none on the pieces it cut off at punctuation
    [" 올해", " 매출은", " 3", ".5", "%", " 늘었고,", ' "안녕', '"이라고', " 말했다."],
    # other providers: whole words without a space
    EXPECTED.split(),
], ids=["whisper", "plain"])
def test_korean_keeps_its_spaces(words):
    cues = resegment(texts=[{"text": "".join(words), "start": 0.0, "end": 1.0, "words": _timed(words)}], language="ko")

    assert [cue["text"].strip() for cue in cues] == [EXPECTED]


def test_korean_zero_length_cue_is_joined_with_a_space():
    assert BaseRecogn(detect_language="ko").join_word_flag == " "
    assert BaseRecogn(detect_language="ja").join_word_flag == ""


def test_camb_keeps_korean_spaces(monkeypatch, tmp_path):
    client = MagicMock()
    client.transcription.get_transcription_task_status.return_value = SimpleNamespace(status="SUCCESS", run_id=1)
    client.transcription.get_transcription_result.return_value = SimpleNamespace(
        transcript=[SimpleNamespace(start=0.0, end=2.0, text=EXPECTED, speaker="")])
    monkeypatch.setitem(sys.modules, "camb", MagicMock())
    monkeypatch.setitem(sys.modules, "camb.client", SimpleNamespace(CambAI=lambda **kwargs: client))
    monkeypatch.setattr(_camb, "_get_camb_lang_id", lambda code: 1)
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"")
    recognizer = _camb.CambRecogn.__new__(_camb.CambRecogn)
    vars(recognizer).update(detect_language="ko", audio_file=str(audio), proxy_str="", max_speakers=-1,
                            signal=lambda **kwargs: None, _exit=lambda: False)

    assert [cue["text"] for cue in recognizer._exec()] == [EXPECTED]


def test_qwen_asr_local_keeps_korean_spaces(monkeypatch, tmp_path):
    asr, aligner, transformers = MagicMock(), MagicMock(), MagicMock()
    asr.decode.return_value = [{"transcription": EXPECTED, "language": "Korean"}]
    aligner.prepare_forced_aligner_inputs.return_value = (MagicMock(), [])
    aligner.decode_forced_alignment.return_value = [[
        {"text": word["word"], "start_time": word["start"], "end_time": word["end"]} for word in _timed(EXPECTED.split())]]
    transformers.AutoProcessor.from_pretrained.side_effect = [asr, aligner]
    monkeypatch.setitem(sys.modules, "torch", MagicMock())
    monkeypatch.setitem(sys.modules, "transformers", transformers)
    cuts, out = tmp_path / "cuts.json", tmp_path / "out.json"
    cuts.write_text(json.dumps([{"filename": "audio.wav", "start_time": 0, "end_time": 1000}]), encoding="utf-8")

    ok, error = qwen3asr_fun(cut_audio_list=str(cuts), logs_file=str(tmp_path / "log"), detect_language="ko",
                             force_align=True, out_json=str(out), cache_folder=str(tmp_path))

    assert ok, error
    assert [cue["text"].strip() for cue in json.loads(out.read_text(encoding="utf-8"))] == [EXPECTED]
