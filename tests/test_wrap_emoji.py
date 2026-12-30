import pytest

from videotrans.util.help_srt import simple_wrap


@pytest.mark.parametrize("start", range(9, 17))
@pytest.mark.parametrize(
    "emoji",
    [
        pytest.param("👍🏽", id="skin-tone"),
        pytest.param("👩‍💻", id="joined"),
        pytest.param("👨‍👩‍👧‍👦", id="family"),
        pytest.param("👩🏽‍❤️‍👨🏻", id="joined-with-modifiers"),
        pytest.param("🇨🇳", id="flag"),
    ],
)
def test_emoji_is_kept_at_the_wrap_boundary(start, emoji):
    text = "中" * start + emoji + "文" * 20

    lines = simple_wrap(text, 15, "zh-cn").split("\n")

    assert len(lines) > 1
    assert "".join(lines) == text
    assert any(emoji in line for line in lines)


@pytest.mark.parametrize("start", range(9, 17))
def test_consecutive_flags_can_wrap_between_pairs(start):
    flags = ("🇨🇳", "🇯🇵", "🇮🇳", "🇹🇭")
    text = "中" * start + "".join(flags) + "文" * 20

    lines = simple_wrap(text, 15, "zh-cn").split("\n")

    assert "".join(lines) == text
    assert all(any(flag in line for line in lines) for flag in flags)
    # Inside the run, advance by one only when the limit lands inside a pair.
    assert len(lines[0]) == 15 + (start < 15 and start % 2 == 0)
