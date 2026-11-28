# effect-checker: working in this repo

Two essays in `docs/` and the code they walk through. Until 2026-11-28
they were appendices A and B of Thinking in Python
(`https://github.com/BruceEckel/ThinkingInPython`); Bruce moved them
here so the code could carry the MIT license. Bruce's writing style
rules in the global `~/.claude/CLAUDE.md` apply to the essays and the
README.

## This project stands alone

Nothing here imports from the book's repo, reads a file in it, or
needs it installed. A fresh clone, `uv sync`, and the four checks
below are the whole setup, and CI runs them on a runner that holds
this repo and nothing else. Keep it that way:

- Every dependency comes from PyPI (`uv.lock` has no path or git
  source). `checker/` and `utils/` import the standard library and
  one another; `pytest` serves the tests, and Stateless serves one
  program, `tracking/effect_variable.py`.
- The two book helpers the code uses, `record.py` and `result.py`,
  are copies in `utils/`. Never replace a copy with a path into the
  book's `Examples/`.
- `tools/check_docs.py` and `tools/run.py` find the repo root from
  their own location and read nothing outside it.
- The essays link the book's site for background reading. A link is
  the only tie: no listing, test, or tool follows one.

## Source of truth: the `.py` files, not the essays

This is the reverse of the book, where the Markdown is the source and
`Examples/` is generated. Here you edit the file under `tracking/`,
`checker/`, or `utils/`, then copy the change into the listing in the
essay.

- A listing is a ```python block whose first line is `# name.py`, and
  that comment is also the first line of the file.
- A file can be shown in parts. A later block that opens with
  `# name.py (continued)` appends to the file after one blank line.
  The `(continued)` line appears in the essay and never in the file.
- `#:` lines at column 0 are the program's stdout, in order.
- A bare listing name belongs to the essay's directory:
  `effect_tracking.md` shows `tracking/`, `effect_checker.md` shows
  `checker/`. `utils/effect_rows.py` is shown with its directory.
- Prose points at a listing line with a `# [n]` tag in the code and
  `` `[n]` `` in the prose.

## The checks

```text
uv run pytest
uv run python tools/check_docs.py
uv run ruff check
uv run ty check
```

`tools/check_docs.py` fails when a listing differs from its file, when
a file under `tracking/` or `checker/` has no listing, and when a
program's stdout differs from its `#:` lines. It rewrites nothing.
Listings are 60 columns wide (`line-length` in `pyproject.toml`);
`tools/` uses 88 through `tools/ruff.toml`. Run one program with
`uv run python tools/run.py check_files.py`, which sets the import
path and runs it from its own directory.

## The self-check marker is a claim, not an observation

`checker/check_files.py` runs the checker on six of its own files, on
itself, and on `utils/result.py`. Its `#:` lines show rows for the
three edge functions, their module, and `result.Ok.bind ['Unknown']`.
The essay says every core function is absent from that output, which
is its claim that the core is pure.

An edit to `effect_table.py`, `call_names.py`, `function_facts.py`,
`local_types.py`, `infer_rows.py`, `row_check.py`, or
`utils/result.py` can add a call the checker cannot resolve: a method
on a loop variable, on a record's field, or on an imported constant.
`check_docs.py` then fails on `check_files.py`. Never repair that by
changing the `#:` lines. Give the checker a written type (an annotated
parameter, a small helper function), as the essay's paragraph on the
"four changes to the checker's own code" describes.
`greeting_check.py` and `third_party_stub.py` carry findings in their
`#:` lines too, with prose tied to each line.

## Carried over from the book

`utils/record.py` (chapter 18) and `utils/result.py` (chapter 42) are
copies. No essay shows them, and `check_docs.py` exempts them from the
every-file-is-shown check. A change to either in the book does not
reach here, and `result.py` is an input to the self-check, so read the
section above before syncing it.

The essays link the book's chapters at `https://thinkinginpython.com/`
by page and anchor, and the book links this repo's essays by GitHub
URL in its chapters 01, 44, and 47 and in its README. A renamed file
or heading under `docs/` breaks those links, and GitHub still serves
the page for a missing anchor, so nothing fails. That check belongs to
the book: in a clone of the book's repo that sits beside this one,
`uv run tip effect-links` compares the book's URLs with this clone.
It is the book's tool and optional here. Nothing checks the links
that run the other way, from the essays to the book's site.

## Claims to probe again after a `ty` or Stateless upgrade

`uv.lock` pins the tools, and `docs/effect_tracking.md` makes claims
about them that carry no version string:

- `reveal_type(ask)` reports `def ask(prompt: str) -> str`, and
  `reveal_type(twice(hello))` reports
  `Generator[Need[Console], Any, None]`.
- `ty` and Pyright have no plugin interface; mypy has one.
- `tracking/effect_variable.py` wraps its call in a declared
  `hello_twice()`. Written inline as
  `run(supply(Console())(twice)(hello))`, the call passes `ty` and
  draws `reportArgumentType` from Pyright, which does not subtract the
  `Need` through the generic. Keep the wrapper unless both checkers
  accept the inline form.

The essays' counts of calls in "the book's chapter listings" (roughly
6,800, nearly four in five resolving by name) were measured in the
book repo and cannot be re-measured here.
