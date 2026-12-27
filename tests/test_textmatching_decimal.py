import sys
from types import SimpleNamespace

import pytest

from . import test_textmatching_empty_alignment

run_alignment = test_textmatching_empty_alignment.run_alignment


@pytest.mark.parametrize(
    ("transcript", "expected_cues"),
    [
        pytest.param("3.14", ["3.14"], id="decimal"),
        pytest.param("1,000", ["1,000"], id="thousands"),
        pytest.param("12:30", ["12:30"], id="time"),
        pytest.param("It costs 5. Then", ["It costs 5.", "Then"], id="sentence"),
        pytest.param(
            "It costs 5. 6 people came",
            ["It costs 5.", "6 people came"],
            id="sentence-before-number",
        ),
        pytest.param("1, 2, 3", ["1,", "2,", "3"], id="spaced-list"),
        pytest.param("x²,3", ["x²,", "3"], id="superscript-before-comma"),
        pytest.param("a.b", ["a.", "b"], id="letters"),
        pytest.param("5。6", ["5。", "6"], id="chinese-full-stop"),
        pytest.param("3 . 14", ["3 .", "14"], id="spaces"),
        pytest.param("１２：３０", ["１２：３０"], id="fullwidth-time"),
        pytest.param("5： Then", ["5：", "Then"], id="fullwidth-colon-before-letter"),
        pytest.param("١,٠٠٠", ["١,٠٠٠"], id="arabic-indic-digits"),
        pytest.param(".5", ["5"], id="leading-period"),
        pytest.param("5.", ["5."], id="trailing-period"),
        pytest.param("3..14", ["3.", "14"], id="consecutive-periods"),
        pytest.param("3.\n14", ["3.", "14"], id="newline"),
        pytest.param("1" * 49 + ".5", ["1" * 49 + ".", "5"], id="max-length"),
        pytest.param("1,234.56!", ["1,234.56!"], id="mixed-separators"),
    ],
)
def test_alignment_numeric_separators(run_alignment, monkeypatch, transcript, expected_cues):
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
    assert [cue.splitlines()[2] for cue in srt.strip().split("\n\n")] == expected_cues
