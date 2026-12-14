from videotrans.util.help_role import get_piper_role


def test_lithuanian_piper_voices_are_exposed():
    roles = get_piper_role()["lt"]
    assert roles["lt_LT-ingute-medium"] == "lt_LT-ingute-medium"
    assert roles["lt_LT-reginute1-medium"] == "lt_LT-reginute1-medium"
