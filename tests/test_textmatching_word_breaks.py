import sys
from types import SimpleNamespace

import pytest

from . import test_textmatching_empty_alignment

run_alignment = test_textmatching_empty_alignment.run_alignment


def align(run_alignment, monkeypatch, transcript):
    module = sys.modules["textmatching_under_test"]
    original_init = module.AlignmentWorker.__init__

    def init(self, *args):
        original_init(self, *args)
        self.text_content = transcript

    monkeypatch.setattr(module.AlignmentWorker, "__init__", init)
    worker = run_alignment([SimpleNamespace(word=transcript, start=1.0, end=2.0)])

    worker.error_signal.emit.assert_not_called()
    worker.finished_signal.emit.assert_called_once()
    srt = worker.finished_signal.emit.call_args.args[0]
    return [cue.splitlines()[2] for cue in srt.strip().split("\n\n")]


@pytest.mark.parametrize(
    ("transcript", "expected_cues"),
    [
        pytest.param(
            "Сегодня мы поговорим о том почему инвесторы снова покупают золото",
            ["Сегодня мы поговорим о том почему", "инвесторы снова покупают золото"],
            id="russian",
        ),
        pytest.param(
            "Сьогодні ми говоримо про всі п’ять банків",
            ["Сьогодні ми говоримо про всі п’ять", "банків"],
            id="ukrainian-apostrophe",
        ),
        pytest.param(
            "Σήμερα θα μιλήσουμε για το χρυσάφι και τις τιμές",
            ["Σήμερα θα μιλήσουμε για το χρυσάφι", "και τις τιμές"],
            id="greek",
        ),
        pytest.param(
            "Dzisiaj opowiem dlaczego największą zmianą będą samochody",
            ["Dzisiaj opowiem dlaczego największą", "zmianą będą samochody"],
            id="polish",
        ),
        pytest.param(
            "Hôm nay chúng ta sẽ nói về những điều mới",
            ["Hôm nay chúng ta sẽ nói về những", "điều mới"],
            id="vietnamese",
        ),
        pytest.param(
            "اليوم سنتحدث عن السبب الذي يجعل الناس يشترون الذهب",
            ["اليوم سنتحدث عن السبب الذي يجعل", "الناس يشترون الذهب"],
            id="arabic",
        ),
        pytest.param(
            "आज हम बात करेंगे कि लोग सोना क्यों खरीदते हैं",
            ["आज हम बात करेंगे कि लोग सोना क्यों", "खरीदते हैं"],
            id="hindi-vowel-signs",
        ),
        pytest.param(
            "And that is why most folks don’t like it",
            ["And that is why most folks don’t", "like it"],
            id="english-curly-apostrophe",
        ),
        pytest.param(
            "Сегодня мы поговорим о деньгах, потом о ценах",
            ["Сегодня мы поговорим о деньгах,", "потом о ценах"],
            id="comma-after-long-line",
        ),
    ],
)
def test_alignment_keeps_words_whole(run_alignment, monkeypatch, transcript, expected_cues):
    assert align(run_alignment, monkeypatch, transcript) == expected_cues


@pytest.mark.parametrize(
    "transcript",
    [
        pytest.param("今天我们来聊一聊为什么投资者又开始大量购买黄金以及接下来金价会怎么走", id="chinese"),
        pytest.param("今日はなぜ投資家たちがまた金を買い始めたのかについてゆっくりお話しします", id="japanese"),
        pytest.param("วันนี้เราจะมาพูดถึงเหตุผลที่นักลงทุนกลับมาซื้อทองคำอีกครั้ง", id="thai"),
        pytest.param("오늘은투자자들이왜다시금을사기시작했는지에대해서이야기해보겠습니다", id="korean"),
    ],
)
def test_alignment_still_breaks_scripts_without_spaces(run_alignment, monkeypatch, transcript):
    assert align(run_alignment, monkeypatch, transcript) == [
        transcript[i:i + 30] for i in range(0, len(transcript), 30)
    ]


@pytest.mark.parametrize(
    "transcript",
    [
        pytest.param("Thank you for watching this video", id="english"),
        pytest.param("Спасибо что досмотрели это видео", id="russian"),
    ],
)
def test_alignment_keeps_last_line_without_punctuation(run_alignment, monkeypatch, transcript):
    assert align(run_alignment, monkeypatch, transcript) == [transcript]
