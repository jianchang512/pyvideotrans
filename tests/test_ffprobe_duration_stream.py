import json

from videotrans.util import _ffprobe


def get_time(monkeypatch, tmp_path, streams, format_duration="20.0"):
    media = tmp_path / "media.mp4"
    media.touch()
    probe = {"streams": streams, "format": {"duration": format_duration}}
    monkeypatch.setattr(_ffprobe, "runffprobe", lambda cmd: json.dumps(probe))
    return _ffprobe.get_video_info(media, video_time=True)


def test_audio_first_uses_video_stream_duration(monkeypatch, tmp_path):
    streams = [
        {"codec_type": "audio", "duration": "3.0"},
        {"codec_type": "video", "duration": "10.0"},
    ]

    assert get_time(monkeypatch, tmp_path, streams) == 10000


def test_video_first_keeps_video_stream_duration(monkeypatch, tmp_path):
    streams = [
        {"codec_type": "video", "duration": "10.0"},
        {"codec_type": "audio", "duration": "3.0"},
    ]

    assert get_time(monkeypatch, tmp_path, streams) == 10000


def test_audio_only_keeps_audio_stream_duration(monkeypatch, tmp_path):
    streams = [{"codec_type": "audio", "duration": "3.0"}]

    assert get_time(monkeypatch, tmp_path, streams) == 3000


def test_video_without_duration_uses_format_duration(monkeypatch, tmp_path):
    streams = [
        {"codec_type": "audio", "duration": "3.0"},
        {"codec_type": "video"},
    ]

    assert get_time(monkeypatch, tmp_path, streams, "10.0") == 10000


def test_audio_first_parses_video_clock_duration(monkeypatch, tmp_path):
    streams = [
        {"codec_type": "audio", "duration": "3.0"},
        {"codec_type": "video", "duration": "00:01:02.50"},
    ]

    assert get_time(monkeypatch, tmp_path, streams) == 62500


def test_audio_with_cover_art_keeps_audio_stream_duration(monkeypatch, tmp_path):
    streams = [
        {"codec_type": "audio", "duration": "3.0"},
        {
            "codec_type": "video",
            "codec_name": "mjpeg",
            "duration": "0.04",
            "disposition": {"attached_pic": 1},
        },
    ]

    assert get_time(monkeypatch, tmp_path, streams) == 3000


def test_audio_cover_art_is_not_reported_as_video(monkeypatch, tmp_path):
    media = tmp_path / "audio.m4a"
    media.touch()
    probe = {
        "streams": [
            {"codec_type": "audio", "codec_name": "aac", "duration": "3.0"},
            {
                "codec_type": "video",
                "codec_name": "mjpeg",
                "width": 600,
                "height": 600,
                "r_frame_rate": "25/1",
                "duration": "0.04",
                "disposition": {"attached_pic": 1},
            },
        ],
        "format": {"duration": "3.0"},
    }
    monkeypatch.setattr(_ffprobe, "runffprobe", lambda cmd: json.dumps(probe))

    info = _ffprobe.get_video_info(media)

    assert info["video_streams"] == 0
    assert info["video_codec_name"] == ""
    assert (info["width"], info["height"]) == (0, 0)
