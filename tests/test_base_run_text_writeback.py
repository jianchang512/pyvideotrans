import pytest

from videotrans.configure.config import app_cfg, settings
from videotrans.configure.excepts import TranslateSrtError
from videotrans.task.taskcfg import SrtItem
from videotrans.translator import _base
from videotrans.translator._base import BaseTrans


class CannedTrans(BaseTrans):
    def _item_task(self, data, prev_text=None, next_text=None):
        self.calls.append((data, prev_text, next_text))
        return self.outputs.pop(0)


def _translate(monkeypatch, tmp_path, source, outputs, trans_thread=5):
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(app_cfg, "exit_soft", False)
    monkeypatch.setattr(_base, "TEMP_ROOT", tmp_path.as_posix())
    monkeypatch.setitem(settings, "aisendsrt", False)
    monkeypatch.setitem(settings, "trans_thread", trans_thread)

    translator = CannedTrans(
        text_list=[SrtItem(text=text, line=i + 1) for i, text in enumerate(source)],
        source_code="zh-cn",
        target_code="English",
        is_test=True,
    )
    translator.outputs = list(outputs)
    translator.calls = []
    return translator, translator.run()


def test_run_text_writes_two_batches_back_in_order(monkeypatch, tmp_path):
    translator, result = _translate(
        monkeypatch,
        tmp_path,
        ["一", "二", "三"],
        ["One\nTwo", "Three"],
        trans_thread=2,
    )

    assert [item["text"] for item in result] == ["One", "Two", "Three"]
    assert len(translator.calls) == 2


def test_run_text_strips_echoed_line_prefixes(monkeypatch, tmp_path):
    _, result = _translate(
        monkeypatch,
        tmp_path,
        ["一", "二"],
        ["[0] One\n[1] Two"],
    )

    assert [item["text"] for item in result] == ["One", "Two"]


def test_run_text_pads_missing_lines_with_empty_text(monkeypatch, tmp_path):
    _, result = _translate(
        monkeypatch,
        tmp_path,
        ["一", "二"],
        ["One"],
    )

    assert [item["text"] for item in result] == ["One", ""]


def test_run_text_rejects_an_all_empty_translation(monkeypatch, tmp_path):
    with pytest.raises(TranslateSrtError):
        _translate(
            monkeypatch,
            tmp_path,
            ["一", "二"],
            ["\n"],
        )
