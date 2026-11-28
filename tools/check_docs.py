"""Check that the essays in docs/ and the Python files they show still agree.

The .py files are the source of truth. Each essay shows its code in fenced
```python blocks, and this tool makes three checks:

1. Listings match files. Every file assembled from the essays' listings must
   equal the file on disk, after line endings are normalized to newlines. A
   missing file is reported, and a mismatch prints a short unified diff.
2. Every file is shown. Every .py file under tracking/, checker/, and utils/
   must be a listing in some essay, except the utils/ files named in
   UNSHOWN_FILES.
3. Scripts print what their markers say. Every .py file under tracking/ and
   checker/ that is not a test and holds at least one #: line is run from its
   own directory, and its stdout must equal the lines its #: comments record.

A listing is a block opened by a line that is exactly ```python whose first
line is a path comment, `# name.py` or `# dir/name.py`. The path comment is
part of the file, so the file's first line is that same comment. A path with
a directory is relative to the repository root. A bare name lives in the
essay's own code directory, named in CODE_DIRS.

A file can span several blocks. A later block whose path comment ends in
`(continued)` appends to the file after one blank line. Its path comment marks
the seam in the essay and is dropped, so the file is the blocks joined by
blank lines, each part after the first without its path comment. A
`(continued)` block with no earlier
block of its file in the same essay is an error. A python block with no path
comment is a fragment, and fences in other languages hold no listings, so the
tool skips both.

A line that starts with `#:` in column 0 records one line of expected stdout:
`#: text` is the line `text`, and a bare `#:` is an empty line. A script's #:
lines, in order, are its whole expected stdout.

Run it as `uv run python tools/check_docs.py`. The optional `--root PATH`
checks a copy of the repository instead of the one that holds this file.
"""

import argparse
import difflib
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

DOCS: Final[str] = "docs"

# A bare name in a path comment resolves into the essay's code directory.
CODE_DIRS: Final[dict[str, str]] = {
    "effect_tracking.md": "tracking",
    "effect_checker.md": "checker",
}

# Directories whose every .py file must appear as a listing.
SHOWN_DIRS: Final[tuple[str, ...]] = ("tracking", "checker", "utils")

# These utils/ files are carried over from the book, and no essay shows them.
UNSHOWN_FILES: Final[frozenset[str]] = frozenset(
    {"utils/record.py", "utils/result.py"}
)

# Directories whose scripts run for check 3, and the import path they need.
SCRIPT_DIRS: Final[tuple[str, ...]] = ("tracking", "checker")
IMPORT_DIRS: Final[tuple[str, ...]] = ("utils", "checker", "tracking")

PATH_COMMENT: Final[re.Pattern[str]] = re.compile(
    r"# ((?:[\w.-]+/)*[\w.-]+\.py)( \(continued\))?"
)
FENCE: Final[str] = "```"
PYTHON_FENCE: Final[str] = "```python"
MARKER: Final[str] = "#:"
TIMEOUT: Final[int] = 60
DIFF_LINES: Final[int] = 40
STDERR_LINES: Final[int] = 10


@dataclass(frozen=True)
class Block:
    doc: Path
    line: int
    lines: tuple[str, ...]


@dataclass
class Listing:
    doc: Path
    parts: list[str] = field(default_factory=list)

    def text(self) -> str:
        joined = "\n\n".join(part.rstrip("\n") for part in self.parts)
        return joined + "\n"


@dataclass
class Problems:
    count: int = 0

    def report(self, message: str, details: list[str] | None = None) -> None:
        # Print each failure as it is found, so a slow script run does not
        # hide the earlier findings.
        self.count += 1
        print(message)
        for line in details or []:
            print(f"    {line}")


def python_blocks(doc: Path) -> list[Block]:
    """Return each ```python block in a doc, with the line that opens it."""
    blocks: list[Block] = []
    body: list[str] | None = None
    is_python = False
    start = 0
    lines = doc.read_text(encoding="utf-8").splitlines()
    for number, line in enumerate(lines, start=1):
        if body is None:
            if line.startswith(FENCE):
                # Any fence opens a block, so a ``` inside a koka or text
                # block is never mistaken for the start of a listing.
                body, is_python, start = [], line == PYTHON_FENCE, number
        elif line.strip() == FENCE:
            if is_python:
                blocks.append(Block(doc, start, tuple(body)))
            body = None
        else:
            body.append(line)
    return blocks


def resolve(doc: Path, root: Path, name: str) -> Path:
    if "/" in name:
        return root / name
    return root / CODE_DIRS[doc.name] / name


def listings(root: Path, problems: Problems) -> dict[Path, Listing]:
    """Assemble every listing file from the docs, keyed by its path on disk."""
    found: dict[Path, Listing] = {}
    for doc in sorted((root / DOCS).glob("*.md")):
        for block in python_blocks(doc):
            first = block.lines[0] if block.lines else ""
            match = PATH_COMMENT.fullmatch(first)
            if match is None:
                continue
            name, continued = match.group(1), match.group(2)
            path = resolve(doc, root, name)
            where = f"{doc.relative_to(root).as_posix()}:{block.line}"
            text = "\n".join(block.lines)
            listing = found.get(path)
            if continued:
                if listing is None or listing.doc != doc:
                    problems.report(
                        f"{where}: {name} (continued) has no earlier block"
                    )
                    continue
                # The path comment names the file in the essay, but the file
                # holds one comment, the first part's.
                listing.parts.append("\n".join(block.lines[1:]))
            elif listing is not None:
                problems.report(f"{where}: {name} is shown twice")
            else:
                found[path] = Listing(doc, [text])
    return found


def capped(lines: list[str]) -> list[str]:
    if len(lines) <= DIFF_LINES:
        return lines
    rest = len(lines) - DIFF_LINES
    return [*lines[:DIFF_LINES], f"... ({rest} more lines)"]


def diff(
    before: list[str], after: list[str], before_name: str, after_name: str
) -> list[str]:
    lines = difflib.unified_diff(
        before, after, before_name, after_name, lineterm=""
    )
    return capped(list(lines))


def check_listings(
    root: Path, found: dict[Path, Listing], problems: Problems
) -> int:
    """Check 1: compare each assembled listing with its file."""
    matched = 0
    for path, listing in found.items():
        relative = path.relative_to(root).as_posix()
        if not path.is_file():
            problems.report(f"{relative}: shown in {listing.doc.name}, no file")
            continue
        on_disk = path.read_text(encoding="utf-8")
        on_disk = on_disk.replace("\r\n", "\n").replace("\r", "\n")
        shown = listing.text()
        if shown == on_disk:
            matched += 1
            continue
        problems.report(
            f"{relative}: differs from its listing in {listing.doc.name}",
            diff(
                shown.splitlines(),
                on_disk.splitlines(),
                f"{DOCS}/{listing.doc.name}",
                relative,
            ),
        )
    return matched


def check_shown(root: Path, found: dict[Path, Listing], problems: Problems) -> None:
    """Check 2: every source file must appear as a listing."""
    for directory in SHOWN_DIRS:
        for path in sorted((root / directory).glob("*.py")):
            relative = path.relative_to(root).as_posix()
            if relative not in UNSHOWN_FILES and path not in found:
                problems.report(f"{relative}: no essay shows this file")


def expected_output(source: str) -> list[str]:
    expected: list[str] = []
    for line in source.splitlines():
        if line.startswith(MARKER):
            text = line.removeprefix(MARKER)
            expected.append(text.removeprefix(" "))
    return expected


def script_env(root: Path) -> dict[str, str]:
    env = dict(os.environ)
    paths = [str(root / directory) for directory in IMPORT_DIRS]
    if existing := env.get("PYTHONPATH"):
        paths.append(existing)
    env["PYTHONPATH"] = os.pathsep.join(paths)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def check_script(
    root: Path, path: Path, expected: list[str], problems: Problems
) -> bool:
    relative = path.relative_to(root).as_posix()
    try:
        # The script runs from its own directory because check_files.py
        # opens ../utils/result.py by a relative path.
        result = subprocess.run(
            [sys.executable, path.name],
            cwd=path.parent,
            env=script_env(root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        problems.report(f"{relative}: no exit after {TIMEOUT} seconds")
        return False
    if result.returncode != 0:
        tail = result.stderr.splitlines()[-STDERR_LINES:]
        problems.report(f"{relative}: exit code {result.returncode}", tail)
        return False
    wanted = [line.rstrip() for line in expected]
    actual = [line.rstrip() for line in result.stdout.splitlines()]
    if actual == wanted:
        return True
    problems.report(
        f"{relative}: stdout differs from its #: lines",
        diff(wanted, actual, f"{relative} #: lines", "stdout"),
    )
    return False


def check_scripts(root: Path, problems: Problems) -> int:
    """Check 3: run each script that records output and compare its stdout."""
    passed = 0
    for directory in SCRIPT_DIRS:
        for path in sorted((root / directory).glob("*.py")):
            if path.name.startswith("test_"):
                continue
            expected = expected_output(path.read_text(encoding="utf-8"))
            if expected and check_script(root, path, expected, problems):
                passed += 1
    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="repository root to check (default: the one holding this tool)",
    )
    root: Path = parser.parse_args().root.resolve()
    problems = Problems()
    found = listings(root, problems)
    matched = check_listings(root, found, problems)
    check_shown(root, found, problems)
    passed = check_scripts(root, problems)
    if problems.count:
        print(f"{problems.count} problem(s)")
        return 1
    print(
        f"{matched} listings match their files; "
        f"{passed} scripts print their #: output"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
