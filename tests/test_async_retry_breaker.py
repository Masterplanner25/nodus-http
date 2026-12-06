"""#4: get_async and post_async use the RetryConfig and the circuit breaker,
the same as the sync methods."""
import asyncio
import logging

import httpx
import pytest
import respx
from nodus_circuit_breaker import CircuitBreaker, CircuitOpenError

from nodus_http import HttpClient, RetryConfig

FAST = RetryConfig(max_attempts=3, backoff_ms=0, exponential=False)
URL = "https://api.test/x"


def _client(**kw):
    return HttpClient(base_url="https://api.test", **kw)


def test_get_async_retries_a_retryable_status():
    with respx.mock:
        route = respx.get(URL).mock(side_effect=[httpx.Response(503), httpx.Response(503),
                                                 httpx.Response(200, json={"ok": True})])
        r = asyncio.run(_client(retry=FAST).get_async("/x"))
    # Through 0.1.0: one attempt, the 503 returned.
    assert route.call_count == 3
    assert r.ok and r.json == {"ok": True}


def test_post_async_retries_a_transport_error():
    with respx.mock:
        route = respx.post(URL).mock(side_effect=[httpx.ConnectError("refused"),
                                                  httpx.Response(201, json={"id": 1})])
        r = asyncio.run(_client(retry=FAST).post_async("/x", json={"a": 1}))
    assert route.call_count == 2
    assert (r.status_code, r.json) == (201, {"id": 1})


def test_get_async_without_retry_makes_one_attempt_and_returns_the_response():
    with respx.mock:
        route = respx.get(URL).mock(return_value=httpx.Response(503, json={"d": "down"}))
        r = asyncio.run(_client().get_async("/x"))
    assert route.call_count == 1
    assert (r.status_code, r.json) == (503, {"d": "down"})


def test_an_open_breaker_stops_async_requests():
    cb = CircuitBreaker("api", failure_threshold=1, recovery_timeout_secs=60)
    with respx.mock:
        route = respx.get(URL).mock(side_effect=httpx.ConnectError("refused"))
        client = _client(retry=FAST, circuit_breaker=cb)

        async def main():
            for _ in range(2):
                with pytest.raises(CircuitOpenError):
                    await client.get_async("/x")

        asyncio.run(main())
    # Through 0.1.0 every async call reached the network, and the breaker
    # never counted a failure. Now the first failure opens it and the rest
    # are rejected without a request.
    assert route.call_count == 1
    assert cb.state.value == "open"


def test_async_successes_go_through_the_breaker():
    cb = CircuitBreaker("api", failure_threshold=3, recovery_timeout_secs=60)
    with respx.mock:
        respx.get(URL).mock(return_value=httpx.Response(200, json={}))
        asyncio.run(_client(circuit_breaker=cb).get_async("/x"))
    assert cb.state.value == "closed" and cb.failure_count == 0


def test_a_breaker_without_async_call_is_bypassed_with_one_warning(caplog):
    class SyncOnly:
        def __init__(self):
            self.calls = 0

        def call(self, fn):
            self.calls += 1
            return fn()

    breaker = SyncOnly()
    with respx.mock:
        route = respx.get(URL).mock(return_value=httpx.Response(200, json={}))
        client = _client(circuit_breaker=breaker)
        with caplog.at_level(logging.WARNING):
            asyncio.run(client.get_async("/x"))
            asyncio.run(client.get_async("/x"))
    assert route.call_count == 2
    assert breaker.calls == 0                       # not mis-counting the coroutine
    assert caplog.text.count("has no async_call()") == 1


@pytest.mark.parametrize("responses, expected_calls, expected_status", [
    ([503, 503, 503], 3, 503),
    ([500, 200], 2, 200),
    ([404], 1, 404),
])
def test_sync_and_async_behave_the_same(responses, expected_calls, expected_status):
    outcomes = []
    for mode in ("sync", "async"):
        with respx.mock:
            route = respx.get(URL).mock(side_effect=[httpx.Response(s) for s in responses])
            client = _client(retry=FAST)
            r = client.get("/x") if mode == "sync" else asyncio.run(client.get_async("/x"))
            outcomes.append((route.call_count, r.status_code))
    assert outcomes == [(expected_calls, expected_status)] * 2
