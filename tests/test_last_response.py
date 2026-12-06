"""#3: a retryable status on the last attempt is returned as a response, not
replaced by a bare Exception("HTTP 503")."""
import httpx
import pytest
import respx

from nodus_http import HttpClient, RetryConfig

FAST = dict(backoff_ms=0, exponential=False)


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
def test_without_retry_a_retryable_status_is_returned_not_raised(status):
    with respx.mock:
        respx.get("https://api.test/x").mock(
            return_value=httpx.Response(status, json={"detail": "down"}, headers={"Retry-After": "7"}))
        r = HttpClient(base_url="https://api.test").get("/x")
    # Through 0.1.0: raised Exception("HTTP <status>"), and the response was lost.
    assert (r.status_code, r.ok, r.json) == (status, False, {"detail": "down"})
    assert r.headers["retry-after"] == "7"


def test_a_404_is_still_returned_the_same_way():
    with respx.mock:
        respx.get("https://api.test/y").mock(return_value=httpx.Response(404, json={"detail": "nf"}))
        r = HttpClient(base_url="https://api.test").get("/y")
    assert (r.status_code, r.ok) == (404, False)


def test_with_retry_the_last_response_is_returned_after_all_attempts():
    with respx.mock:
        route = respx.get("https://api.test/x").mock(return_value=httpx.Response(503, json={"n": 1}))
        r = HttpClient(base_url="https://api.test", retry=RetryConfig(max_attempts=3, **FAST)).get("/x")
    assert route.call_count == 3
    assert (r.status_code, r.json) == (503, {"n": 1})


def test_with_retry_a_later_success_is_returned():
    with respx.mock:
        route = respx.get("https://api.test/x").mock(side_effect=[
            httpx.Response(503), httpx.Response(200, json={"ok": True})])
        r = HttpClient(base_url="https://api.test", retry=RetryConfig(max_attempts=3, **FAST)).get("/x")
    assert route.call_count == 2
    assert r.ok and r.json == {"ok": True}


def test_a_transport_error_on_every_attempt_is_still_raised():
    with respx.mock:
        respx.get("https://api.test/x").mock(side_effect=httpx.ConnectError("refused"))
        with pytest.raises(httpx.ConnectError):
            HttpClient(base_url="https://api.test", retry=RetryConfig(max_attempts=2, **FAST)).get("/x")


def test_a_transport_error_after_retryable_statuses_is_raised():
    # The last attempt's outcome is what the caller gets.
    with respx.mock:
        respx.get("https://api.test/x").mock(side_effect=[
            httpx.Response(503), httpx.ConnectError("refused")])
        with pytest.raises(httpx.ConnectError):
            HttpClient(base_url="https://api.test", retry=RetryConfig(max_attempts=2, **FAST)).get("/x")
