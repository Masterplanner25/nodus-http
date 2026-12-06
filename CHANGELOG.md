# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versioning: [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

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

[0.1.0]: https://pypi.org/project/nodus-http/0.1.0/
