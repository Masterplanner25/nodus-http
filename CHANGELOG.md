# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versioning: [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

---

## [0.2.0] — 2026-12-06

**A call that raised now returns.** A retryable status (429, 500, 502, 503, 504 by
default) on the last attempt returns the `HttpResponse` (#3), where it used to raise
`Exception("HTTP 503")`. Code that caught that exception should check
`response.ok` instead. **The async methods now retry and use the circuit breaker**
(#4): an open breaker rejects `get_async`/`post_async` with `CircuitOpenError`, and
async failures count toward opening it. Under the README's Compatibility rules, a
change to which errors are raised makes the next release a minor (0.2.0).

### Fixed

- **#3: a retryable status on the last attempt raised a bare `Exception` and lost the
  response.** `_execute` returned a response only if it was 2xx or not in
  `retryable_status_codes`. On the last attempt it raised `Exception(f"HTTP {status}")`
  instead, dropping the status, headers (`Retry-After`) and body. Because the default
  without `retry=` is `RetryConfig(max_attempts=1)` with the default codes, a client
  with no retry configured raised on a single 503 while returning a 404. Now the last
  attempt's response is returned whatever its status, and the retryable codes only
  decide whether to try again. Transport errors are still retried and the last one
  re-raised.
- **#4: `get_async` and `post_async` ignored the `RetryConfig` and the circuit breaker.**
  They called `httpx.AsyncClient` directly and made one attempt, so an open breaker
  didn't stop them and their failures weren't counted. They now go through
  `_execute_async`, which shares the retry decision and backoff with the sync
  `_execute` and calls the breaker's `async_call()`. A custom breaker with only
  `.call(fn)` can't wrap an `await`, so async requests bypass it as before, now with a
  warning logged once per client.

### Removed

- **#5: the `[otel]` and `[retry]` extras.** They installed `opentelemetry-api` and
  `tenacity`, which nothing in the package imports: retry is built in and the trace ID
  comes from `get_trace_id_fn`. `pip install "nodus-http[otel]"` now warns that the
  extra doesn't exist and installs the package without it, so no install breaks. The
  package description no longer says "OTel trace propagation".

### Added

- **`py.typed`.** The package already had type hints, but without this marker mypy
  and other type checkers ignored them in an installed copy.
- **PyPI metadata.** Adds classifiers (Python 3.11–3.13, `Framework :: AsyncIO`,
  `Typing :: Typed`), keywords, and Changelog and Issues links. `license` is now the
  SPDX expression `"MIT"` rather than the deprecated `{ text = ... }` table.
- **README: "Compatibility".** Lists what nodus-sdk and callers rely on
  (`HttpClient`'s keywords, `HttpResponse`, the breaker's `.call(fn)`, the
  `X-Trace-ID` header) and which changes break them.

---

## [0.1.0] — 2026-05-31

Initial release.

### Added

- **`HttpClient`** — `httpx` wrapper with optional circuit breaker, retry, and
  trace header injection. Constructor arguments, all keyword-only:
  `base_url`, `timeout`, `retry`, `circuit_breaker`, `get_trace_id_fn`,
  `default_headers`. With no `retry`, one attempt is made.
  Sync methods: `get`, `post`, `put`, `delete`.
  Async methods: `get_async`, `post_async` (no retry, no circuit breaker).

- **`HttpResponse`** — normalised response. Fields: `status_code`, `headers`,
  `body` (bytes), `json` (parsed body, or `None`). Property: `ok` (2xx bool).

- **`RetryConfig`** — retry settings. Fields: `max_attempts` (default 3),
  `retryable_status_codes` (tuple, default `(429, 500, 502, 503, 504)`),
  `backoff_ms` (default 200), `exponential` (bool, default True).
  Retries on any exception during an attempt and on retryable status codes.

- **`inject_trace_headers(headers, get_trace_id_fn)`** — adds `X-Trace-ID`
  to a headers dict using the result of `get_trace_id_fn()`. No-op if
  `get_trace_id_fn` is `None` or returns `None`.

- **13 tests** in `tests/test_http.py`. Uses `respx` for request mocking.

- **One required dependency:** `httpx>=0.24.0`. Optional extras:
  `[circuit-breaker]`, `[otel]`, `[retry]`. Only `[circuit-breaker]` is used by
  the code; `[otel]` and `[retry]` install packages nothing imports.

No git tags or GitHub releases exist for this package; each version links to
its PyPI release.

[0.2.0]: https://github.com/Masterplanner25/nodus-http/releases/tag/v0.2.0
[0.1.0]: https://pypi.org/project/nodus-http/0.1.0/
