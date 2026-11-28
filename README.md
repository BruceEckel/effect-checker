# effect-checker

[![CI](https://github.com/BruceEckel/effect-checker/actions/workflows/ci.yml/badge.svg)](https://github.com/BruceEckel/effect-checker/actions/workflows/ci.yml)

A static checker for Effect rows written in Python's `typing.Annotated`,
and the two essays that explain it.

An *Effect* is anything a function does beyond computing its result:
printing, reading a file, calling the network, reading the clock.
*Effect tracking* puts the Effects a function can perform into its signature,
as an *Effect row*, and has a tool verify each row against the function's body.
Python has no Effect tracking.
This project asks how much of it you can have with the Python of today.

## The Essays

- [Effect Tracking](docs/effect_tracking.md) states the tracking problem,
  says why a language that tracks Effects natively solves it best,
  writes an Effect row inside `Annotated`,
  and analyzes the tool that would check those rows.
- [An Effect Checker](docs/effect_checker.md) builds the part of that tool that needs no type inference.
  The checker is about 450 lines.
  It reads source text, resolves the calls it can, infers a row for every function,
  and reports each declared row that the function's body exceeds.

Both essays began as appendices to the book [Thinking in Python](https://thinkinginpython.com/),
and they assume the four chapters of its Effects part, which you can read online at that link.
The book's license, CC BY-NC-ND, rules out commercial use and the distribution of changed versions.
The essays and the code live here under the MIT license, so you can use and change them.

## A Row and a Check

`performs()` writes a function's Effect row into its return annotation.
`check()` takes source text by module name and returns the row of every function,
with a finding for each function whose body performs an Effect its row leaves out:

```python
# greeting_check.py
from typing import Final
from row_check import check, lines

GREETING: Final[str] = '''
from typing import Annotated
from effect_rows import performs

class Ask: ...
class Tell: ...

def ask(prompt: str) -> Annotated[str, performs(Ask)]:
    return input(prompt)

def tell(message: str) -> Annotated[None, performs(Tell)]:
    print(message)

def greet() -> Annotated[None, performs(Ask, Tell)]:
    name: str = ask("What is your name? ")
    tell(f"Hello, {name}!")

def shout(message: str) -> None:
    tell(message.upper())

def quiet() -> Annotated[None, performs()]:
    shout("hi")
'''
for line in lines(check({"greeting": GREETING})):
    print(line)
#: greeting.ask ['Ask']
#: greeting.tell ['Tell']
#: greeting.greet ['Ask', 'Tell']
#: greeting.shout ['Tell']
#: ! greeting.ask undeclared Console
#: ! greeting.tell undeclared Console
#: ! greeting.quiet undeclared Tell
```

The `#:` lines are the program's output.
`shout()` declares no row, so the checker infers `['Tell']` from its call to `tell()`.
A line that starts with `!` is a finding.
`ask()` calls `input()`, which the checker's table of the standard library lists under `Console`,
and `ask()`'s row leaves `Console` out.
`quiet()` declares itself pure with an empty `performs()` and reaches `tell()` through `shout()`.

A call the checker cannot resolve adds an Effect named `Unknown` to the caller's row.
The checker never counts an unresolved call as pure, so its limits show in its output.
[What the Checker Resolves, and What It Cannot See](docs/effect_checker.md#what-the-checker-resolves-and-what-it-cannot-see)
lists both sides.

## Layout

The modules are flat files that import one another by name,
so each listing in an essay is the file of that name, character for character.

| Directory | Contents |
|---|---|
| `docs/` | The two essays |
| `tracking/` | The two programs from Effect Tracking |
| `checker/` | The checker, its demonstration programs, and its tests |
| `utils/` | `effect_rows.py` (`performs()` and `row()`), and the book's `record.py` and `result.py` |
| `tools/` | `check_docs.py` and `run.py` |

The `.py` files are the source.
When you change one, copy the change into the listing in its essay.
`tools/check_docs.py` fails when a listing and its file differ,
and when a program prints something other than its `#:` lines.

## Running It

The project stands alone.
You need [uv](https://docs.astral.sh/uv/) and Python 3.14 or later,
and no copy of the book or of its repository.
`uv sync` installs pytest, ruff, ty, and [Stateless](https://github.com/suned/stateless) from PyPI.
The checker, in `checker/` and `utils/`, imports the standard library alone.
Stateless serves one program, `tracking/effect_variable.py`.

```text
uv sync
uv run pytest
uv run python tools/check_docs.py
uv run python tools/run.py greeting_check.py
uv run python tools/run.py check_files.py
```

`tools/run.py` runs one program from `tracking/` or `checker/` with the three code directories on the import path.
`check_files.py` runs the checker on its own source.
The output lists the three functions at the checker's edge, the module's top-level code,
and `Ok.bind()`, whose callback the checker cannot resolve.
`lines()` prints a function when its row holds an Effect,
so the absence of every core function shows that the core is pure.

`uv run ruff check` lints the code and `uv run ty check` type-checks it.
The listings are 60 columns wide so that they read on a phone without wrapping.

## License

[MIT](LICENSE), for the code and the essays.
