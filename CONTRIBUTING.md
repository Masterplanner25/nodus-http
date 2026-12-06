# Contributing to nodus-http

## Setup

```bash
git clone https://github.com/Masterplanner25/nodus-http.git
cd nodus-http
pip install -e ".[dev]"
```

The `dev` extra includes `respx` for request mocking and `nodus-circuit-breaker`
for circuit breaker integration tests.

## Running tests

```bash
pytest tests/ -q
```

## Code style

- Python 3.11+
- `httpx` is the one required dependency — all other integrations are injected
- `circuit_breaker`, `retry`, `get_trace_id_fn` are all optional
  constructor args — never require them
- Use `respx` for mocking HTTP responses in tests

## Changing the client's API or behaviour

nodus-sdk builds `HttpClient` with the keywords `timeout`, `base_url`,
`circuit_breaker` and `retry`, and downstream services read the `X-Trace-ID`
header. Read [Compatibility](README.md#compatibility) in the README before
renaming either, or before changing `HttpResponse`, what gets retried, or which
errors are raised. In the PR, say what existing callers will see.

## Submitting changes

`main` is protected. Every change goes through a pull request, including the
maintainer's.

1. Fork the repo, or create a branch from `main`.
2. Add tests for any new behaviour.
3. Add an entry under `## [Unreleased]` in `CHANGELOG.md`, in the same PR.
4. Open a pull request saying what changes and why.
5. CI (`.github/workflows/ci.yml`) runs two jobs:
   - **`test`**:
     - pytest on Python 3.11, 3.12 and 3.13;
     - builds the wheel and sdist and checks them with `twine check`;
     - installs the wheel and makes a real request to a local server
       (`.github/wheel_smoke.py`).
   - **`dependents`**: nodus-sdk's nodus-http tests against your branch.

   The PR can merge only when `test` passes and the branch is up to date with
   `main`. Use "Update branch" on the PR if it falls behind. `dependents` isn't
   required, but a failure there usually means a renamed keyword.
