import re
from pathlib import Path

try:
    import tomllib
except ImportError:  # pragma: no cover - Python 3.10
    import tomli as tomllib


ROOT = Path(__file__).parents[1]
UV_SYNC = re.compile(r"\buv[ \t]+sync\b[^`;&|]*")
EXTRA = re.compile(r"[ \t]--extra(?:[ \t]+|=)([\w.-]+)")


def test_documented_uv_sync_extras_are_defined():
    with (ROOT / "pyproject.toml").open("rb") as file:
        project = tomllib.load(file)["project"]
    defined_extras = project.get("optional-dependencies", {})

    markdown_files = sorted([*ROOT.glob("README.md"), *(ROOT / "docs").glob("*.md")])
    assert markdown_files, "No Markdown files found in README.md or docs/*.md"

    undefined_extras = []
    for path in markdown_files:
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for command in UV_SYNC.finditer(line):
                for extra in EXTRA.findall(command.group()):
                    if extra not in defined_extras:
                        undefined_extras.append(f"{path.relative_to(ROOT)}:{line_number}: {extra}")

    assert not undefined_extras, "Undefined uv sync extras:\n" + "\n".join(undefined_extras)
