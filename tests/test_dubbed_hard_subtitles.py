import json
import shutil
import subprocess
from pathlib import Path

import pytest

from videotrans.configure.config import app_cfg
from videotrans.task import _stage_assemble
from videotrans.task.taskcfg import TaskCfgVTT
from videotrans.task.trans_create import TransCreate
from videotrans.util import help_ffmpeg


def _compose(tmp_path, monkeypatch, *, mode=1, video_ms=2000, audio_ms=3500,
             end_ms=3500, codec="libx264"):
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(app_cfg, "video_codec", codec)
    monkeypatch.setattr(_stage_assemble, "settings", {"hw_decode": True})
    monkeypatch.setattr(_stage_assemble, "get_video_duration", lambda path: video_ms)
    monkeypatch.setattr(_stage_assemble, "get_audio_time", lambda path: audio_ms)
    task = TransCreate(cfg=TaskCfgVTT(
        name=(tmp_path / "source.mp4").as_posix(),
        noextname="talk", uuid="talk-uuid",
        target_dir=tmp_path.as_posix(), cache_folder=tmp_path.as_posix(),
        source_language_code="de", target_language_code="en",
        voice_role="voice", subtitle_type=mode,
    ))
    task.queue_tts = [{"end_time": end_ms}]
    if not Path(task.cfg.novoice_mp4).exists():
        Path(task.cfg.novoice_mp4).write_bytes(b"video")
    Path(task.cfg.target_wav).write_bytes(b"dub")
    monkeypatch.setattr(task, "_hebing_pro", lambda progress: None)
    monkeypatch.setattr(task, "_process_subtitles", lambda: ("talk.ass", "eng"))
    graphs = []

    def encode(cmd, **kwargs):
        if "-filter_complex" in cmd:
            graphs.append(cmd[cmd.index("-filter_complex") + 1])
        (tmp_path / cmd[-1]).write_bytes(b"encoded")

    def hardware(cmd):
        graphs.append(cmd[cmd.index("-filter_complex") + 1])
        raise RuntimeError("use software fallback")

    monkeypatch.setattr(_stage_assemble, "runffmpeg", encode)
    monkeypatch.setattr(task, "_subprocess", hardware)
    task._join_video_audio_srt()
    return graphs


@pytest.mark.parametrize("options", [
    {"audio_ms": 2000}, {"audio_ms": 1800}, {"video_ms": 0},
    {"end_ms": 1900},  # long dub, original subtitle times
    {"mode": 2}, {"mode": 4},
])
def test_no_tail_needed(tmp_path, monkeypatch, options):
    monkeypatch.setattr(help_ffmpeg, "runffprobe", lambda cmd: pytest.fail("unexpected tail probe"))
    graphs = _compose(tmp_path, monkeypatch, **options)
    assert graphs == ([] if "mode" in options else ["[0:v]subtitles=filename='talk.ass'[v_out]"])


def test_bilingual_hardware_and_fallback(tmp_path, monkeypatch):
    # FFmpeg subtracts the input start time before filtering.
    probe = json.dumps({"format": {"start_time": "2.0"}, "packets": [{"pts_time": "3.96"}]})
    monkeypatch.setattr(help_ffmpeg, "runffprobe", lambda cmd: probe)
    graphs = _compose(tmp_path, monkeypatch, mode=3, codec="h264_nvenc")
    render = "tpad=stop_mode=clone:stop_duration=3.500,trim=end=3.500,subtitles=filename='talk.ass'"
    assert graphs == [
        f"[0:v]hwdownload,format=nv12,{render},hwupload_cuda[v_out]",
        f"[0:v]{render}[v_out]",
    ]


def test_preserve_original_frames_past_reported_duration(tmp_path, monkeypatch):
    # With B-frames, the last packet need not have the largest PTS.
    probe = json.dumps({
        "format": {"start_time": "0"}, "packets": [{"pts_time": "1.8"}, {"pts_time": "1.4"}]
    })
    monkeypatch.setattr(help_ffmpeg, "runffprobe", lambda cmd: probe)
    graphs = _compose(tmp_path, monkeypatch, video_ms=1520, audio_ms=1600, end_ms=1600)
    assert graphs == ["[0:v]subtitles=filename='talk.ass'[v_out]"]


def test_packet_before_stream_start_keeps_original_video(tmp_path, monkeypatch):
    probe = json.dumps({"format": {"start_time": "2.0"}, "packets": [{"pts_time": "1.96"}]})
    monkeypatch.setattr(help_ffmpeg, "runffprobe", lambda cmd: probe)
    assert _compose(tmp_path, monkeypatch) == ["[0:v]subtitles=filename='talk.ass'[v_out]"]


def test_failed_tail_probe_keeps_original_video(tmp_path, monkeypatch):
    def failed(cmd):
        raise _stage_assemble.FFmpegError("probe failed")

    monkeypatch.setattr(help_ffmpeg, "runffprobe", failed)
    assert _compose(tmp_path, monkeypatch) == ["[0:v]subtitles=filename='talk.ass'[v_out]"]


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs ffmpeg and ffprobe")
def test_line_after_video_end_is_rendered(tmp_path, monkeypatch):
    ffmpeg = ["ffmpeg", "-nostdin", "-v", "error"]
    if b" subtitles " not in subprocess.check_output(ffmpeg + ["-filters"]):
        pytest.skip("ffmpeg without libass")
    # A stream copy from inside a GOP can report all 125 packets for just 50 visible frames.
    subprocess.check_call(ffmpeg + [
        "-f", "lavfi", "-i", "color=black:s=64x64:r=25:d=5", "-g", "200", "-c:v", "mpeg4", "five.mp4"
    ], cwd=tmp_path)
    subprocess.check_call(ffmpeg + [
        "-ss", "3", "-i", "five.mp4", "-c", "copy", "novoice.mp4"
    ], cwd=tmp_path)
    graph, = _compose(tmp_path, monkeypatch)
    # Draw a white square so the test does not depend on installed fonts.
    (tmp_path / "talk.ass").write_text(
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 64\nPlayResY: 64\n[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        r"Dialogue: 0,0:00:02.50,0:00:03.50,Default,,0,0,0,,{\an7\pos(8,8)\p1}m 0 0 l 32 0 32 32 0 32"
        "\n", encoding="utf-8"
    )
    pixels = subprocess.check_output(ffmpeg + [
        "-i", "novoice.mp4", "-filter_complex", graph,
        "-map", "[v_out]", "-pix_fmt", "gray", "-f", "rawvideo", "-"
    ], cwd=tmp_path)
    size = 64 * 64
    visible = [max(pixels[i:i + size]) > 128 for i in range(0, len(pixels), size)]
    assert visible == [False] * 63 + [True] * 25
