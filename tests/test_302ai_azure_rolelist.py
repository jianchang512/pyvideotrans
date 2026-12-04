from videotrans.configure import constants
from videotrans.util.help_role import get_302ai, get_azure_rolelist


def test_302ai_does_not_mutate_cached_azure_roles():
    get_azure_rolelist.cache_clear()
    get_302ai.cache_clear()
    try:
        azure_roles = get_azure_rolelist()
        original_zh = dict(azure_roles["zh"])
        original_ja = dict(azure_roles["ja"])
        openai_roles = set(constants.OPENAITTS_ROLES.split(","))

        roles_302ai = get_302ai()

        assert openai_roles.issubset(roles_302ai["zh"])
        assert openai_roles.isdisjoint(get_azure_rolelist()["zh"])
        assert get_azure_rolelist()["zh"] == original_zh
        assert get_azure_rolelist()["ja"] == original_ja
    finally:
        get_302ai.cache_clear()
        get_azure_rolelist.cache_clear()
