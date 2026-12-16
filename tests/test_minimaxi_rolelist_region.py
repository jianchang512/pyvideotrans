import json
from pathlib import Path

from videotrans.util import help_role


def test_minimaxi_roles_follow_api_host(monkeypatch, tmp_path):
    voice_dir = Path(help_role.ROOT_DIR) / "videotrans/voicejson"
    filenames = ("minimaxi.json", "minimaxiio.json")
    if not all((voice_dir / name).is_file() for name in filenames):
        voice_dir = tmp_path / "videotrans/voicejson"
        voice_dir.mkdir(parents=True)
        for name, region in zip(filenames, ("cn", "io")):
            (voice_dir / name).write_text(
                json.dumps({"en": {region: f"voice-{region}"}}), encoding="utf-8"
            )
        monkeypatch.setattr(help_role, "ROOT_DIR", str(tmp_path))

    expected = [
        {lang: {"No": "No"} | voices for lang, voices in
         json.loads((voice_dir / name).read_text(encoding="utf-8-sig")).items()}
        for name in filenames
    ]
    missing = object()
    original_api = help_role.params.get("minimaxi_api", missing)
    help_role._load_minimaxi_rolelist.cache_clear()
    try:
        assert expected[0] != expected[1]
        for host, voices in zip(
            ("api.minimax.cn", "api.minimax.io", "api.minimax.cn"),
            (expected[0], expected[1], expected[0]),
        ):
            help_role.params["minimaxi_api"] = host
            assert help_role.get_minimaxi_rolelist() == voices
    finally:
        if original_api is missing:
            help_role.params.pop("minimaxi_api", None)
        else:
            help_role.params["minimaxi_api"] = original_api
        help_role._load_minimaxi_rolelist.cache_clear()
