import pytest

from videotrans.configure.excepts import TranslateSrtError
from videotrans.task.taskcfg import SrtItem
from videotrans.translator._base import BaseTrans


def _make_srt_item(text, line):
    return SrtItem(
        text=text,
        line=line,
        start_time=(line - 1) * 1000,
        end_time=line * 1000,
        startraw="00:00:00,000",
        endraw="00:00:01,000",
        time="00:00:00,000 --> 00:00:01,000",
    )


class StubTrans(BaseTrans):
    def _item_task(self, data, prev_text=None, next_text=None):
        return self.results.pop(0)

    def _get_cache(self, it):
        return self.cached_results.pop(0)

    def _set_cache(self, it, result):
        pass

    def _exit(self):
        return False

    def signal(self, **kwargs):
        pass


def _run_text(batch_sizes, results, cached_results=None):
    source_lines = [
        f"source {line}"
        for line in range(1, sum(batch_sizes) + 1)
    ]
    text_list = [
        _make_srt_item(text, line)
        for line, text in enumerate(source_lines, start=1)
    ]
    translator = StubTrans(
        text_list=text_list,
        source_code="en",
        target_code="fr",
    )
    translator.wait_sec = 0
    translator.results = list(results)
    translator.cached_results = list(
        cached_results if cached_results is not None else [None] * len(batch_sizes)
    )
    batches = []
    offset = 0
    for size in batch_sizes:
        batches.append(source_lines[offset:offset + size])
        offset += size

    translated = translator._run_text(batches)
    return [item["text"] for item in translated]


def test_short_first_batch_keeps_later_batches_aligned():
    assert _run_text([2, 2], ["un", "trois\nquatre"]) == [
        "un",
        "",
        "trois",
        "quatre",
    ]


def test_short_last_batch_pads_its_missing_line():
    assert _run_text([2, 2], ["un\ndeux", "trois"]) == [
        "un",
        "deux",
        "trois",
        "",
    ]


def test_equal_line_counts_are_unchanged():
    assert _run_text([2, 1], ["un\ndeux", "trois"]) == [
        "un",
        "deux",
        "trois",
    ]


def test_extra_lines_are_merged_into_the_last_line():
    assert _run_text([2], ["un\ndeux\nsuite"]) == [
        "un",
        "deux suite",
    ]


def test_short_cached_batch_keeps_later_batch_aligned():
    assert _run_text(
        [2, 2],
        ["trois\nquatre"],
        cached_results=["un", None],
    ) == ["un", "", "trois", "quatre"]


def test_missing_index_keeps_later_translations_on_their_cues():
    assert _run_text([3, 1], ["[0] un\n[2] trois", "[0] quatre"]) == [
        "un", "", "trois", "quatre",
    ]


def test_out_of_order_cached_indices_are_local_to_each_batch():
    assert _run_text(
        [1, 2], ["[0] un"], cached_results=[None, "[ 1 ] trois\n[0] deux"],
    ) == ["un", "deux", "trois"]


@pytest.mark.parametrize("result", [
    "[0] un\n[0] deux",
    "[0] un\n[3] deux",
    "[0] un\ndeux",
    "[1] un\n[2] deux",
])
def test_ambiguous_indices_keep_positional_fallback(result):
    assert _run_text([3], [result]) == ["un", "deux", ""]


@pytest.mark.parametrize(
    "results",
    [
        ["", ""],
        ["   \n  ", "\t"],
        ["[0]\n[1]", "[0]"],
    ],
)
def test_all_empty_batches_raise_translate_srt_error(results):
    with pytest.raises(TranslateSrtError):
        _run_text([2, 1], results)


def test_none_result_from_item_task_raises_translate_srt_error():
    with pytest.raises(TranslateSrtError):
        _run_text([2], [None])


def test_partial_empty_translation_does_not_raise():
    assert _run_text([2, 2], ["", "trois\n"]) == ["", "", "trois", ""]
