import shutil
import subprocess

import pytest

from videotrans.configure.config import app_cfg
from videotrans.task._rate import SpeedRate


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not found")
def test_concat_video_in_cache_with_apostrophe(tmp_path, monkeypatch):
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    cache = tmp_path / "editor's cut"
    cache.mkdir()
    video = cache / "novoice.mp4"
    rate = SpeedRate(queue_tts=[], cache_folder=cache.as_posix(), novoice_mp4=video.as_posix())
    monkeypatch.setattr(rate, "_hebing_pro", lambda *args: None)

    clips = []
    for i, color in enumerate(("black", "white")):
        path = cache / f"clip_{i}.mp4"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color={color}:s=64x64:r=25:d=0.4",
             "-c:v", "mpeg4", "-g", "1", str(path)],
            check=True,
        )
        clips.append({"filename": path.as_posix(), "actual_duration": 400})

    rate._concat_video(clips)

    # Check the first luma sample of each frame to catch missing or reordered clips.
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(video), "-pix_fmt", "yuv420p", "-f", "rawvideo", "-"]
    )
    luma = raw[::64 * 64 * 3 // 2]
    assert len(luma) == 20
    assert max(luma[:10]) < 40
    assert min(luma[10:]) > 210
