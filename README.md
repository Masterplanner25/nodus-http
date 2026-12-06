# nodus-http

**Outbound HTTP client with circuit breaker, retry, and trace ID propagation.**

Wraps `httpx` with optional circuit-breaker protection, configurable retry
logic, and trace ID header injection. All integrations are constructor-injected
— no globals or module-level configuration.

> **Status:** v0.1.0 — published on [PyPI](https://pypi.org/project/nodus-http/).

---

## Install

```bash
pip install nodus-http

# With circuit breaker:
pip install "nodus-http[circuit-breaker]"
```

`[circuit-breaker]` is the only extra. Retry is built in (`RetryConfig`), and
trace propagation is the `get_trace_id_fn` callback described below, so neither
needs another package; to send an OpenTelemetry trace ID, return it from that
callback. Through 0.1.0 the package also declared `[otel]` and `[retry]` extras,
which installed `opentelemetry-api` and `tenacity` but enabled nothing (#5).
Asking pip for them now prints a warning that the extra doesn't exist and
installs the package without them.

---

## What it provides

| Component | Purpose |
|---|---|
| `HttpClient` | `httpx` wrapper with circuit breaker, retry, and trace headers |
| `HttpResponse` | Normalised response: `status_code`, `headers`, `body`, `json`, `ok` |
| `RetryConfig` | Retry settings: max attempts, retryable status codes, backoff |
| `inject_trace_headers` | Add `X-Trace-ID` to a headers dict via callback |

---

## Quick start

```python
from nodus_http import HttpClient

client = HttpClient(base_url="https://api.example.com", timeout=10.0)
response = client.get("/users/123")

if response.ok:
    data = response.json  # the decoded body, or None if the response is not JSON
```

`HttpClient` takes keyword arguments only.

---

## HttpClient

```python
from nodus_http import HttpClient, RetryConfig
from nodus_circuit_breaker import CircuitBreaker

client = HttpClient(
    base_url="https://api.example.com",
    timeout=10.0,
    default_headers={"Authorization": "Bearer my-token"},
    retry=RetryConfig(
        max_attempts=3,
        retryable_status_codes=(429, 502, 503, 504),
        backoff_ms=200,
        exponential=True,
    ),
    circuit_breaker=CircuitBreaker("api.example.com", failure_threshold=5),
    get_trace_id_fn=lambda: "trace-abc",  # optional: () -> str | None
)

# Sync
response = client.get("/path", params={"page": 2})
response = client.post("/path", json={"key": "value"})
response = client.post("/path", data=b"raw body")
response = client.put("/path", json={"key": "value"})
response = client.delete("/path")

# Async
response = await client.get_async("/path")
response = await client.post_async("/path", json={"key": "value"})
```

The sync methods are `get`, `post`, `put` and `delete`; the async methods are
`get_async` and `post_async`. There is no generic `request` method and no
async `put` or `delete`. A path that starts with `http://` or `https://` is
used as is; any other path is appended to `base_url`.

### What the client does on failure

- **Without `retry=`, the client makes one attempt.** It uses
  `RetryConfig(max_attempts=1)`, which keeps the default
  `retryable_status_codes`. A bare `RetryConfig()` is different: it makes 3
  attempts (see below).
- **Once the attempts run out, the last response is returned**, whatever its
  status, like any other non-2xx response (`ok == False`), with its headers
  (`Retry-After`) and body. A status in `retryable_status_codes` only decides
  whether to try again. So a client built without `retry=` never raises because
  of a status code. Through 0.1.0 a retryable status on the last attempt raised
  a bare `Exception("HTTP 503")` and the response was lost, even with no `retry=`
  (#3).
- **Any exception during an attempt is retried**, including httpx transport
  errors and `CircuitOpenError`. The last exception is re-raised.
- **The async methods behave the same way.** `get_async` and `post_async` use
  the same `RetryConfig` (waiting with `asyncio.sleep`) and go through the
  circuit breaker's `async_call()`. Through 0.1.0 they made one request and
  ignored both (#4).
- Each attempt opens a new `httpx.Client`, so connections are not pooled
  between requests.

---

## HttpResponse

```python
response.ok           # True if 2xx
response.status_code  # int
response.headers      # dict
response.body         # bytes
response.json         # parsed JSON, or None (an attribute, not a method)
response.body.decode()  # the body as text; there is no .text attribute
```

`json` is filled only when the response's `Content-Type` contains `json` and
the body parses. Otherwise it is `None`.

---

## RetryConfig

```python
from nodus_http import RetryConfig

config = RetryConfig(
    max_attempts=3,
    retryable_status_codes=(429, 502, 503, 504),
    backoff_ms=100,
    exponential=True,   # waits about 100ms, then 200ms, between the 3 attempts
)
```

`RetryConfig()` defaults: `max_attempts=3`, `retryable_status_codes=(429, 500,
502, 503, 504)`, `backoff_ms=200`, `exponential=True`. `max_attempts` counts
every attempt, so `1` means no retry.

Retries fire on any exception during an attempt and on responses with a
status in `retryable_status_codes`. Any other status, 4xx or 5xx, is returned
without a retry. A retry after a status code adds 0 to 50 ms of random jitter
to the wait; a retry after an exception does not. Retry applies to the sync
and async methods alike.

---

## Trace header injection

```python
from nodus_http import inject_trace_headers

headers = {"Content-Type": "application/json"}
headers = inject_trace_headers(headers, get_trace_id_fn=lambda: "trace-abc")
# headers now includes "X-Trace-ID": "trace-abc"
```

`inject_trace_headers` returns a new dict and leaves the one passed in
unchanged. When `get_trace_id_fn` is `None`, or returns `None` or an empty
string, the headers come back without `X-Trace-ID`.

Pass `get_trace_id_fn` to `HttpClient` to inject the trace ID automatically
on every request, sync and async.

---

## Circuit breaker

Pass any object with a `.call(fn)` method as `circuit_breaker`. The sync
methods use `.call(fn)`; the async methods use `await breaker.async_call(fn)`,
where `fn` is a coroutine function, if the breaker has one. A breaker with only
`.call` can't correctly wrap an `await`, so async requests bypass it and the
client logs a warning once. The `nodus-circuit-breaker` package provides a
compatible `CircuitBreaker` with both:

```bash
pip install "nodus-http[circuit-breaker]"
```

```python
from nodus_http import HttpClient
from nodus_circuit_breaker import CircuitBreaker

cb = CircuitBreaker("my-api", failure_threshold=3, recovery_timeout_secs=30)
client = HttpClient(base_url="https://api.example.com", circuit_breaker=cb)
```

When the circuit is open, the sync and async methods raise `CircuitOpenError`.
The breaker counts exceptions only: a response with an error status, such as a
503, is a success as far as the breaker is concerned.

---

## Compatibility

Code depends on this package in four places:
- **`HttpClient`'s keywords.** nodus-sdk's `HttpBridge` builds
  `HttpClient(timeout=..., base_url=..., circuit_breaker=..., retry=...)` from
  the package root, so those names are a contract. CI's `dependents` job runs
  nodus-sdk's nodus-http tests against every change here.
- **`HttpResponse`'s fields and `ok`,** which callers read.
- **The circuit breaker.** Any object with `.call(fn)` works. `async_call(fn)`
  is used when present and is optional, so nothing else may be required of it.
- **The `X-Trace-ID` header.** Downstream services read it to join traces.

**What counts as breaking:**

| Change | Effect on existing code | Kind |
|---|---|---|
| `HttpClient` export, or one of its keywords, removed or renamed | nodus-sdk and callers break | Breaking |
| An `HttpResponse` field removed, renamed or retyped | Callers reading it break | Breaking |
| The breaker is required to have more than `.call(fn)` | Custom breakers break | Breaking |
| The trace header renamed | Services reading it lose the trace | Breaking |
| What gets retried, or which errors are raised | Callers' handling changes | Breaking (behaviour) |
| New optional keyword, method or field | None | Compatible |

Before 1.0, a compatible change takes a patch release and a breaking change a
minor release (0.x → 0.x+1). A breaking change's CHANGELOG entry opens by saying
what breaks.

---

## Design

- **`httpx` required.** All other integrations (circuit breaker, retry, trace)
  are injected and optional.
- **No globals.** All configuration is per-`HttpClient` instance.
- **Normalised response.** `HttpResponse` wraps httpx responses with a
  consistent interface regardless of sync/async path.

---

## Development

```bash
pip install -e ".[dev]"
pytest tests/ -q
```

Tests use `respx` for request mocking.

---

## License

MIT — see [LICENSE](LICENSE).
