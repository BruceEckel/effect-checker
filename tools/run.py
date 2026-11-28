"""Run one program from tracking/ or checker/ the way the essays assume.

    uv run python tools/run.py greeting_check.py
    uv run python tools/run.py check_files.py

The modules import one another by bare name (`from row_check import
check`), and they import `record`, `result`, and `effect_rows` from
utils/, so all three code directories go on the import path. The
program runs from its own directory because `check_files.py` opens
`../utils/result.py` by relative path.
"""

import os
import subprocess
import sys
from pathlib import Path
from typing import Final

ROOT: Final[Path] = Path(__file__).resolve().parent.parent
# Searched in this order for the program; all three go on the path.
PROGRAM_DIRS: Final[tuple[str, ...]] = ("checker", "tracking")
CODE_DIRS: Final[tuple[str, ...]] = ("utils", *PROGRAM_DIRS)


def find(name: str) -> Path | None:
    """The program called `name`, with or without its `.py`."""
    filename = name if name.endswith(".py") else f"{name}.py"
    for directory in PROGRAM_DIRS:
        candidate = ROOT / directory / Path(filename).name
        if candidate.is_file():
            return candidate
    return None


def environment() -> dict[str, str]:
    """The current environment with the code directories importable."""
    paths = [str(ROOT / directory) for directory in CODE_DIRS]
    if existing := os.environ.get("PYTHONPATH"):
        paths.append(existing)
    return {**os.environ, "PYTHONPATH": os.pathsep.join(paths)}


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python tools/run.py <program>, for example greeting_check.py")
        return 2
    program = find(sys.argv[1])
    if program is None:
        print(f"{sys.argv[1]}: no such program in {' or '.join(PROGRAM_DIRS)}/")
        return 2
    return subprocess.run(
        [sys.executable, program.name], cwd=program.parent, env=environment()
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
