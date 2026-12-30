# Python workflow

Use uv from the repository root for all Python work. Run `uv sync --locked`
after checkout. Use `uv run --locked python` for scripts and modules, including
tests, benchmarks and Mac builds. Face recognition is opt-in. Use `bash mac/build.sh --faces`
for its isolated uv environment and bundle. Use sys.executable for Python child processes
inside the managed runtime.

Manage dependencies with uv add and uv remove. Keep pyproject.toml and uv.lock
in sync and check with `uv lock --check`. Avoid ad hoc installs or system Python.

Run `uv run --locked python -m unittest discover -s tests` before delivery.
For Mac runtime changes, build with `bash mac/build.sh` and
test with `uv run --locked python mac/smoke.py "runs/The Networker.app"`.
