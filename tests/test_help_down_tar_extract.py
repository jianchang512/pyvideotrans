import io
import os
import stat
import tarfile

import pytest

from videotrans.util.help_down import _extract_tar_gz


def _make_tar_gz(path, entries):
    with tarfile.open(path, "w:gz") as archive:
        for info, payload in entries:
            if payload is not None:
                info.size = len(payload)
                archive.addfile(info, io.BytesIO(payload))
            else:
                archive.addfile(info)


def test_tar_extract_flattens_single_top_directory_and_preserves_exec_and_sibling_symlink(tmp_path):
    local_dir = tmp_path / "models"
    archive_path = tmp_path / "release.tar.gz"
    exe = tarfile.TarInfo("pkg/llama-server")
    exe.mode = 0o755
    _make_tar_gz(
        archive_path,
        [
            (exe, b"#!/bin/sh\n"),
            (tarfile.TarInfo("pkg/libfoo.0.dylib"), b"dylib"),
            (_link(tarfile.SYMTYPE, "pkg/libfoo.dylib", "libfoo.0.dylib"), None),
            (tarfile.TarInfo("pkg/sub/config.json"), b"{}"),
        ],
    )

    _extract_tar_gz(archive_path, local_dir)

    assert (local_dir / "llama-server").read_bytes() == b"#!/bin/sh\n"
    if os.name != "nt":
        assert stat.S_IMODE((local_dir / "llama-server").stat().st_mode) & stat.S_IXUSR
        assert (local_dir / "libfoo.dylib").is_symlink()
    assert (local_dir / "libfoo.0.dylib").read_bytes() == b"dylib"
    assert (local_dir / "libfoo.dylib").read_bytes() == b"dylib"
    assert (local_dir / "sub/config.json").read_bytes() == b"{}"
    assert not (local_dir / "pkg").exists()


def test_tar_extract_flattens_same_named_child_without_self_deletion(tmp_path):
    local_dir = tmp_path / "models"
    archive_path = tmp_path / "crispasr.tar.gz"
    _make_tar_gz(
        archive_path,
        [
            (tarfile.TarInfo("crispasr/crispasr"), b"binary"),
            (tarfile.TarInfo("crispasr/readme.txt"), b"ok"),
        ],
    )

    _extract_tar_gz(archive_path, local_dir)

    assert (local_dir / "crispasr").read_bytes() == b"binary"
    assert (local_dir / "readme.txt").read_bytes() == b"ok"


def test_tar_extract_allows_dot_prefixed_archive(tmp_path):
    local_dir = tmp_path / "models"
    archive_path = tmp_path / "dot.tar.gz"
    dot_dir = tarfile.TarInfo("./")
    dot_dir.type = tarfile.DIRTYPE
    _make_tar_gz(
        archive_path,
        [
            (dot_dir, None),
            (tarfile.TarInfo("./nested/model.bin"), b"ok"),
        ],
    )

    _extract_tar_gz(archive_path, local_dir)

    assert (local_dir / "nested/model.bin").read_bytes() == b"ok"


@pytest.mark.parametrize(
    "case,make_entry",
    [
        ("traversal", lambda: (tarfile.TarInfo("../escaped.txt"), b"pwn")),
        ("nested_traversal", lambda: (tarfile.TarInfo("a/b/../../../escaped.txt"), b"pwn")),
        ("backslash_traversal", lambda: (tarfile.TarInfo("..\\escaped.txt"), b"pwn")),
        ("absolute_path", lambda: (tarfile.TarInfo("/tmp/escaped.txt"), b"pwn")),
        ("drive_prefix", lambda: (tarfile.TarInfo("C:escaped.txt"), b"pwn")),
        ("symlink_escape", lambda: (_link(tarfile.SYMTYPE, "link", "/etc/passwd"), None)),
        ("symlink_parent", lambda: (_link(tarfile.SYMTYPE, "sub/link", "../../outside"), None)),
        ("hardlink_escape", lambda: (_link(tarfile.LNKTYPE, "hard", "../outside"), None)),
        ("fifo_device", lambda: (_typed(tarfile.FIFOTYPE, "pipe"), None)),
    ],
)
def test_tar_extract_rejects_unsafe_members_without_writing(tmp_path, case, make_entry):
    local_dir = tmp_path / "models"
    archive_path = tmp_path / f"{case}.tar.gz"
    _make_tar_gz(archive_path, [(tarfile.TarInfo("benign.txt"), b"ok"), make_entry()])

    with pytest.raises(tarfile.TarError):
        _extract_tar_gz(archive_path, local_dir)

    assert not (local_dir / "benign.txt").exists()
    assert not (tmp_path / "escaped.txt").exists()


def _link(link_type, name, target):
    info = tarfile.TarInfo(name)
    info.type = link_type
    info.linkname = target
    return info


def _typed(member_type, name):
    info = tarfile.TarInfo(name)
    info.type = member_type
    return info
