# nodus-http — Claude instructions

## What this is, and where it sits

An outbound HTTP client: `HttpClient` wraps `httpx` with optional circuit breaker,
`RetryConfig` retry, and `X-Trace-ID` propagation (`inject_trace_headers`), returning a
normalised `HttpResponse`. Sync and async methods. Published to **PyPI** as `nodus-http`
(module `nodus_http`). One required dependency, `httpx`; `nodus-circuit-breaker` is an
optional extra (any object with `.call(fn)` works; the async methods use its
`async_call(fn)` when it has one, and bypass it with a one-time warning when not).

- It does **not** depend on `nodus-lang` and is **not** a registered dependent (not in
  `tools/nodus_lang_dependents.json` in the language repo, `C:\dev\Coding Language`).
- **nodus-sdk depends on it** (`nodus-sdk[http]`). `HttpBridge.client()` in
  `C:\dev\nodus-sdk\nodus_sdk\bridges\http.py` does `_require("nodus_http", "HttpClient")`
  and constructs it with the keywords **`timeout`, `base_url`, `circuit_breaker`,
  `retry`**. Keep `HttpClient` exported from the package root and keep those keyword
  names; renaming either breaks nodus-sdk.
- **Not to be confused with the scaffold** in the language repo,
  `packages/nodus-http/`, now named `nodus-http-spec` / module `nodus_http_spec`
  (Masterplanner25/Nodus #1154). Before the rename it shipped a module also called
  `nodus_http` with a class `NodusHttpClient`; a dev checkout resolved the import to the
  scaffold, so `nodus-sdk[http]` imported `NodusHttpClient` and never worked against this
  package through nodus-sdk 0.1.3. The language repo's `docs/ecosystem/NODUS_HTTP.md`
  describes the scaffold, **not** this package's API. This repo is the authority.

## Running and testing

```powershell
cd C:\dev\nodus-http
& "C:/dev/Coding Language/.venv/Scripts/python.exe" -m pytest -q
```

Needs the `[dev]` extra: `respx` (request mocking), `pytest-asyncio` (`asyncio_mode =
"auto"` in `pyproject.toml`) and `nodus-circuit-breaker` (`test_circuit_breaker_used`
imports it). The language repo's `.venv` has all of them and this package editable.

To check which `nodus_http` a venv resolves, print `nodus_http.__file__`: it should be
under `C:\dev\nodus-http`, not `packages\`.

`ruff check .` is not clean today and there is no ruff config here, so it is not a gate.

**CI** (`.github/workflows/ci.yml`, since 2026-12-06) has two jobs:
- **`test`**, the required status check on `main` (branches up to date, applied to
  admins). It runs pytest on Python 3.11, 3.12 and 3.13, the versions the classifiers
  list. It builds the wheel and sdist and runs `twine check`. Then it runs
  `.github/wheel_smoke.py` from `/tmp` against the installed wheel, which checks:
  - httpx arrives as a dependency, and `py.typed` and `LICENSE` ship;
  - the four keywords nodus-sdk passes are still keyword-only parameters;
  - a real GET to a server on 127.0.0.1 returns `HttpResponse.json` and carries
    `X-Trace-ID`.

  If the job is renamed, the protection rule has to change with it.
- **`dependents`**, not required. It clones nodus-sdk, installs `[http,dev]` and then
  this checkout over it, and runs `tests/test_bridges_http.py` and
  `tests/test_optional_bridges_attach_something.py`. Skips for other optional
  packages are expected; a skip naming nodus-http fails the job. Locally: 12 passed,
  20 skipped, none of them for nodus-http.

## Gotchas

- **`HttpClient.__init__` is keyword-only** (`*` first) and the retry keyword is
  **`retry`**. Passing `retry_config=` or `base_url` positionally raises `TypeError`.
  Trust `nodus_http/client.py`, not the prose.
- `RetryConfig()` defaults to 3 attempts with exponential backoff from 200 ms, and
  `retryable_status_codes` is a tuple that includes 500. An `HttpClient` built with no
  `retry` uses `RetryConfig(max_attempts=1)`, i.e. no retry, so the two defaults differ.
- `HttpResponse.json` is a field, not a method, and there is no `.text`.
- Retry policy lives in `_final` and `_backoff_seconds`, shared by `_execute` (sync) and
  `_execute_async`. Change the policy there, not in one loop: the two drifted once (#4),
  and `test_sync_and_async_behave_the_same` checks they agree.

## Version: one place

`pyproject.toml` (`version =`). No `__version__`, no test pins it. The status lines in
`README.md` and `llms.txt` name it as prose.

## Release

1. `CHANGELOG.md` `[Unreleased]` → `[X.Y.Z] — date`; bump `pyproject.toml` and the status
   lines.
2. Run the suite. PR to `main` and merge it (`main` requires a PR).
3. Clear `dist/` (it holds older builds), then from a clean tree `python -m build` →
   `python -m twine check dist/*`.
4. `python -m twine upload dist/nodus_http-X.Y.Z*` (account-scoped token in
   `~/.pypirc`). **Never write a token into any file in any repo.**
5. Tag `vX.Y.Z` and create the GitHub release **only after** the upload succeeds.
   0.1.0 was PyPI-only (no tag or release); 0.2.0 (2026-12-06) is the first tagged one.
6. `pip install nodus-http==X.Y.Z` in a fresh venv to confirm. PyPI's JSON API and simple
   index lag for minutes after an upload; that is not a failed upload.
7. If `HttpClient`'s keywords changed, run `C:\dev\nodus-sdk`'s suite against it.

## Repo mechanics

- Default branch `main`. Branch, PR, the user merges. Commit with the
  `Co-Authored-By: Claude <model you are running> <noreply@anthropic.com>` trailer.
- A commit or PR body with `fix`/`close`/`resolve` before `#N` closes issue N on merge,
  even after "not". Only use them for issues the change resolves.
- `CHANGELOG.md` entries go in `[Unreleased]` in the same PR as the change.
- `Session Handoff Summary.md` at the root is gitignored: local notes on where work
  stopped, never committed.
- Write files containing backslashes with the editor tools, not shell heredocs.
