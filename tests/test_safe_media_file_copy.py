from videotrans.util.help_misc import ensure_safe_media_file


def test_copy_fallback_keeps_original_media(monkeypatch, tmp_path):
    source = tmp_path / "clip🔥.mp4"
    source.write_bytes(b"media")

    def hard_link_unsupported(*_):
        raise OSError

    monkeypatch.setattr("videotrans.util.help_misc.os.link", hard_link_unsupported)

    cleaned = ensure_safe_media_file(source)

    assert source.read_bytes() == b"media"
    assert cleaned == (tmp_path / "clip.mp4").as_posix()
    assert (tmp_path / "clip.mp4").read_bytes() == b"media"


def test_trailing_dot_in_stem_creates_safe_media_path(tmp_path):
    source = tmp_path / "clip..mp4"
    source.write_bytes(b"media")

    cleaned = ensure_safe_media_file(source)

    assert cleaned == (tmp_path / "clip.mp4").as_posix()
    assert (tmp_path / "clip.mp4").read_bytes() == b"media"
