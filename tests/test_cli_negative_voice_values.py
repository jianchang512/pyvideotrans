import pytest

import cli


@pytest.mark.parametrize("option, value", [
    ("--voice_rate", "-10%"),
    ("--volume", "-30%"),
    ("--pitch", "-5Hz"),
    ("--voice_rate", "+20%"),
])
@pytest.mark.parametrize("separate", [True, False])
def test_voice_option_takes_a_signed_value(option, value, separate):
    argv = [option, value] if separate else [f"{option}={value}"]
    args = cli.build_parser().parse_args(["--task", "tts", *argv, "--voice_autorate"])
    assert getattr(args, option[2:]) == value
    assert args.voice_autorate


def test_unknown_option_is_still_rejected():
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["--voice_rate", "-x"])
