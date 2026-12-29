import json
import shutil
import subprocess
from pathlib import Path

import pytest

from videotrans.configure.config import app_cfg
from videotrans.task.taskcfg import TaskCfgVTT
from videotrans.task.trans_create import TransCreate
from videotrans.util.help_ffmpeg import get_video_info

SRT = "1\n00:00:00,500 --> 00:00:01,500\nHello\n\n"

pytestmark = pytest.mark.skipif(
    not shutil.which("ffmpeg") or not shutil.which("ffprobe"),
    reason="ffmpeg and ffprobe are required",
)


@pytest.fixture(autouse=True)
def _app(monkeypatch):
    # print progress messages instead of sending them to the GUI
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(app_cfg, "current_status", "ing")
    monkeypatch.setattr(app_cfg, "stoped_uuid_set", set())
    monkeypatch.setattr(app_cfg, "queue_novice", {"talk-uuid": "end"})
    monkeypatch.setattr(app_cfg, "video_codec", "libx264")


def _make_video(path, sound):
    audio = ["-f", "lavfi", "-i", "sine=440:d=2"] if sound else []
    subprocess.run(
        [
            "ffmpeg", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=s=160x120:d=2:r=25",
            *audio, "-c:v", "libx264", "-pix_fmt", "yuv420p", path,
        ],
        check=True,
    )


def _streams(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-of", "json", "-show_streams", path],
        capture_output=True, text=True, check=True,
    )
    return {it["codec_type"]: it for it in json.loads(result.stdout)["streams"]}


@pytest.mark.parametrize("sound", [False, True], ids=["silent", "with-sound"])
@pytest.mark.parametrize("subtitle_type", [1, 2], ids=["hard", "soft"])
def test_subtitles_are_added_without_dubbing(tmp_path, sound, subtitle_type):
    video = (tmp_path / "talk.mp4").as_posix()
    _make_video(video, sound)
    trk = TransCreate(
        cfg=TaskCfgVTT(
            name=video,
            noextname="talk",
            ext="mp4",
            uuid="talk-uuid",
            target_dir=(tmp_path / "out").as_posix(),
            cache_folder=(tmp_path / "tmp").as_posix(),
            source_language_code="en",
            target_language_code="en",
            voice_role="No",
            subtitle_type=subtitle_type,
        )
    )
    Path(trk.cfg.target_dir).mkdir()
    Path(trk.cfg.cache_folder).mkdir()
    Path(trk.cfg.source_sub).write_text(SRT, encoding="utf-8")
    trk.video_info = get_video_info(video)
    # made by prepare()
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-i", video, "-an", "-c:v", "copy",
         trk.cfg.novoice_mp4],
        check=True,
    )

    trk.assembling()

    streams = _streams(trk.cfg.targetdir_mp4)
    assert ("subtitle" in streams) is (subtitle_type == 2)
    assert float(streams["video"]["duration"]) == pytest.approx(2, abs=0.05)
    assert float(streams["audio"]["duration"]) == pytest.approx(2, abs=0.1)
