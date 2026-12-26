"""Submit a job to the hosted REopt API v3 and poll for its result (ADR 0004).

The key travels only in the `X-Api-Key` header to developer.nlr.gov, never in a URL, and
redirects are refused so it cannot follow one to another host (threat model T5).
"""

import http.client
import json
import time
import urllib.error
import urllib.request
from typing import Any

BASE = "https://developer.nlr.gov/api/reopt/stable"
# A user's own key allows 1,000 calls an hour (ADR 0004): enough for several jobs at once.
POLL_SECONDS = 20
# DEMO_KEY allows about 10 calls an hour, and a job takes minutes (Q-003 spike).
# Also the wait after a broken poll, so an API that is down for a minute does not cost the job.
SLOW_POLL_SECONDS = 60
SOLVING = "Optimizing..."
CALL_SECONDS = 120
# A gateway blip while polling should not throw away a job that is still solving.
POLL_FAILURES = 3


class ApiError(Exception):
    """The API refused the job, could not be reached, or did not finish in time."""

    def __init__(self, message: str, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after  # seconds, set only on HTTP 429


# Assumed when a 429 has no usable Retry-After; DEMO_KEY's window is about an hour.
RATE_LIMIT_SECONDS = 300


def _rate_limited(key: str, when: str) -> ApiError:
    hint = (
        "; DEMO_KEY allows only a few jobs an hour, so set NLR_DEVELOPER_API_KEY to your own "
        "free key (developer.nlr.gov/signup)"
        if key == "DEMO_KEY"
        else ""
    )
    return ApiError(f"the REopt API rate limit (HTTP 429) {when}{hint}")


def _retry_after(header: str | None) -> float:
    try:
        return max(0.0, float(header or ""))
    except ValueError:  # missing, or an HTTP date
        return RATE_LIMIT_SECONDS


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_: Any, **__: Any) -> None:
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def _call(url: str, key: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    headers = {"X-Api-Key": key, "Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers)
    try:
        with _OPENER.open(request, timeout=CALL_SECONDS) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read(2000).decode("utf-8", "replace")
        wait = _retry_after(exc.headers.get("Retry-After")) if exc.code == 429 else None
        raise ApiError(f"the REopt API returned HTTP {exc.code}: {detail}", wait) from None
    except (
        OSError,
        http.client.HTTPException,
        json.JSONDecodeError,
        UnicodeDecodeError,
    ) as exc:
        raise ApiError(f"no usable answer from developer.nlr.gov: {exc}") from None


def solve(body: dict[str, Any], key: str, deadline_seconds: float) -> dict[str, Any]:
    """The job's results once it stops optimizing; ApiError if that takes past the deadline."""
    deadline = time.monotonic() + deadline_seconds
    try:
        run_uuid = _call(f"{BASE}/job/", key, body).get("run_uuid")
    except ApiError as exc:
        if exc.retry_after is None:
            raise
        raise _rate_limited(key, "refused the job; try again later") from None
    if not isinstance(run_uuid, str):
        raise ApiError("the REopt API accepted the job but returned no run_uuid")
    poll = SLOW_POLL_SECONDS if key == "DEMO_KEY" else POLL_SECONDS
    failures, wait = 0, poll
    # Stop while a whole poll still fits, so the adapter never outlives the deadline.
    while time.monotonic() + wait + CALL_SECONDS < deadline:
        time.sleep(wait)
        wait = poll
        try:
            results = _call(f"{BASE}/job/{run_uuid}/results/", key)
        except ApiError as exc:
            if exc.retry_after is not None:  # rate limited: the job is fine, so wait it out
                wait = max(poll, exc.retry_after)
                if time.monotonic() + wait + CALL_SECONDS >= deadline:
                    raise _rate_limited(key, "outlasts the run's deadline") from None
                continue
            failures += 1
            if failures == POLL_FAILURES:
                raise
            wait = SLOW_POLL_SECONDS
            continue
        failures = 0
        if results.get("status") != SOLVING:
            return results
    raise ApiError(f"REopt job {run_uuid} was still optimizing after {deadline_seconds:.0f} s")
