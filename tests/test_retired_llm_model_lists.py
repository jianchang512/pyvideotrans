# OpenAI shuts down gpt-5 and gpt-5-mini on 2026-12-11 (deprecations page);
# Google shut down gemini-2.5-pro and gemini-2.5-flash on 2026-12-01 (requests auto-route);
# Requesty's google/gemini-2.5-flash is the same model
import pytest

from videotrans.configure._default_params import channel_default_params
from videotrans.configure.constants import (
    CHATGPT_MODELS,
    GEMINI_MODELS,
    REQUESTY_MODELS,
)


@pytest.mark.parametrize(
    ("models", "retired_ids", "default_param"),
    [
        (CHATGPT_MODELS, ["gpt-5", "gpt-5-mini"], "chatgpt_model"),
        (
            GEMINI_MODELS,
            ["gemini-2.5-pro", "gemini-2.5-flash"],
            "gemini_model",
        ),
        (REQUESTY_MODELS, ["google/gemini-2.5-flash"], "requesty_model"),
    ],
    ids=["chatgpt", "gemini", "requesty"],
)
def test_retired_models_are_absent_and_default_is_unchanged(
    models, retired_ids, default_param
):
    entries = models.split(",")
    default = channel_default_params()[default_param]

    assert not any(retired_id in entries for retired_id in retired_ids)
    assert entries[0] == default
    assert default not in retired_ids
