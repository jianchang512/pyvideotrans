import zipfile

from videotrans.util.help_down import _extral_zip


def _make_zip(path, files):
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)


def test_zip_merges_existing_directory_without_nesting(tmp_path):
    local_dir = tmp_path / "models"
    package_dir = local_dir / "pkg"
    package_dir.mkdir(parents=True)
    (package_dir / "old.txt").write_text("keep", encoding="utf-8")
    archive_path = tmp_path / "update.zip"
    _make_zip(archive_path, {"pkg/new.txt": "new"})

    _extral_zip(archive_path, local_dir)

    assert (package_dir / "new.txt").read_text(encoding="utf-8") == "new"
    assert (package_dir / "old.txt").read_text(encoding="utf-8") == "keep"
    assert not (package_dir / "pkg").exists()


def test_zip_overwrites_existing_file(tmp_path):
    local_dir = tmp_path / "models"
    local_dir.mkdir()
    (local_dir / "model.bin").write_text("old", encoding="utf-8")
    archive_path = tmp_path / "update.zip"
    _make_zip(archive_path, {"model.bin": "new"})

    _extral_zip(archive_path, local_dir)

    assert (local_dir / "model.bin").read_text(encoding="utf-8") == "new"


def test_zip_flattens_llama_directory_and_merges_collisions(tmp_path):
    local_dir = tmp_path / "models"
    package_dir = local_dir / "pkg"
    package_dir.mkdir(parents=True)
    (local_dir / "model.bin").write_text("old", encoding="utf-8")
    (package_dir / "old.txt").write_text("keep", encoding="utf-8")
    archive_path = tmp_path / "llama.zip"
    _make_zip(
        archive_path,
        {
            "llama-release/model.bin": "new",
            "llama-release/pkg/new.txt": "new",
        },
    )

    _extral_zip(archive_path, local_dir)

    assert (local_dir / "model.bin").read_text(encoding="utf-8") == "new"
    assert (package_dir / "new.txt").read_text(encoding="utf-8") == "new"
    assert (package_dir / "old.txt").read_text(encoding="utf-8") == "keep"
    assert not (local_dir / "llama-release").exists()


def test_zip_extracts_into_fresh_empty_directory(tmp_path):
    local_dir = tmp_path / "models"
    archive_path = tmp_path / "fresh.zip"
    _make_zip(archive_path, {"pkg/model.bin": "content"})

    _extral_zip(archive_path, local_dir)

    assert (local_dir / "pkg/model.bin").read_text(encoding="utf-8") == "content"
