"""The REopt API adapter without network: golden halves from one recorded job (Tung, 2026-11-20).

Inputs → request equals the recorded request; the recorded response → result equals the golden
file. The live API is exercised by the weekly drift run (#62), never as a merge gate (DEC-015).
"""

import http.server
import json
import os
import threading
from collections.abc import Iterator
from functools import cache
from pathlib import Path
from typing import Any

import pytest
import yaml
from gta_reopt_api import api, onsite_ppa

from hub.loader import load_adapter, schema_error, spec_schema
from hub.runner import Runner
from hub.staging import with_defaults

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "adapters" / "reopt-api"
GOLDEN = ROOT / "tests" / "golden" / "reopt-api"
INPUT = json.loads((ADAPTER / "schemas" / "onsite_ppa.input.json").read_text("utf-8"))


@cache
def golden_text(name: str) -> str:
    return (GOLDEN / name).read_text(encoding="utf-8")


def golden(name: str) -> Any:
    return json.loads(golden_text(name))


def golden_inputs() -> dict[str, Any]:
    inputs = with_defaults(INPUT, golden("onsite_ppa.input.json"))  # as the hub stages them
    for field in ("load_profile", "tou_rates"):
        inputs[field] = str(GOLDEN / inputs[field])  # the hub passes the staged copy's full path
    return inputs


def test_the_request_matches_the_recorded_job() -> None:
    assert onsite_ppa.request(golden_inputs()) == golden("request.json")


def test_the_recorded_response_gives_the_golden_result() -> None:
    result = onsite_ppa.result(golden("response.json"))

    assert result.normalized == golden("onsite_ppa.result.json")
    schema = json.loads((ADAPTER / "schemas" / "onsite_ppa.result.json").read_text("utf-8"))
    assert schema_error(schema, result.normalized) is None
    assert result.engine_version == "API v3, REopt.jl 1.1.0"
    assert any("not a contract price" in w for w in result.warnings)
    assert any("7.0%" in a and "10.0%" in a and "20 years" in a for a in result.assumptions)
    # REopt's own default, which moved the savings by 25 % between versions (#13).
    assert any("electricity cost escalation 2.53%" in a for a in result.assumptions)


def test_echoed_key_and_user_id_are_scrubbed_at_any_depth() -> None:
    echoed = {"api_key": "k", "outputs": {"user_uuid": "u", "PV": [{"api_key": "k", "size_kw": 1}]}}

    assert onsite_ppa.scrub(echoed) == {"outputs": {"PV": [{"size_kw": 1}]}}
    assert "api_key" not in golden_text("response.json")
    assert "user_uuid" not in golden_text("response.json")


def test_a_job_that_is_not_optimal_is_an_error_with_reopts_reasons() -> None:
    response = golden("response.json") | {
        "status": "error",
        "messages": {"errors": {"input": "max_kw must be positive"}},
    }

    with pytest.raises(ValueError, match="max_kw must be positive"):
        onsite_ppa.result(response)


@pytest.mark.parametrize(
    ("text", "reason"),
    [("kw\n" + "1\n" * 8760, "one column named load_kw"), ("load_kw\n1\n", "8760 hourly values")],
)
def test_a_bad_profile_is_rejected(tmp_path: Path, text: str, reason: str) -> None:
    (tmp_path / "load.csv").write_text(text, encoding="utf-8")

    with pytest.raises(ValueError, match=reason):
        onsite_ppa.request(golden_inputs() | {"load_profile": str(tmp_path / "load.csv")})


def test_the_adapter_calls_only_its_manifest_base_url() -> None:
    """spec/README.md: a hosted-API adapter calls only its manifest `base_url`."""
    manifest = yaml.safe_load((ADAPTER / "adapter.yaml").read_text(encoding="utf-8"))

    assert manifest["runtime"]["base_url"] == api.BASE


def test_a_hub_run_without_a_key_fails_and_says_which_key(
    data_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("NLR_DEVELOPER_API_KEY", raising=False)
    inputs = golden("onsite_ppa.input.json")
    runner = Runner(data_root, GOLDEN)

    run = runner.wait(runner.start(load_adapter(ADAPTER), "onsite_ppa", inputs))

    assert schema_error(spec_schema("evidence"), run.evidence) is None
    assert run.evidence["activity"]["status"] == "failed"
    assert "set NLR_DEVELOPER_API_KEY" in run.evidence["activity"]["error"]


def test_a_key_pasted_with_a_line_break_never_reaches_the_record(
    data_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("NLR_DEVELOPER_API_KEY", "not-a-real-key\n")
    runner = Runner(data_root, GOLDEN)

    adapter, inputs = load_adapter(ADAPTER), golden("onsite_ppa.input.json")
    run = runner.wait(runner.start(adapter, "onsite_ppa", inputs))

    assert "not-a-real-key" not in json.dumps(run.evidence)
    assert "no spaces or line breaks" in run.evidence["activity"]["error"]


def test_a_profile_saved_by_excel_is_read(tmp_path: Path) -> None:
    (tmp_path / "load.csv").write_text("load_kw\n" + "1\n" * 8760, encoding="utf-8-sig")
    inputs = golden_inputs() | {"load_profile": str(tmp_path / "load.csv")}

    assert onsite_ppa.request(inputs)["ElectricLoad"]["loads_kw"] == [1.0] * 8760


class _Replay(http.server.BaseHTTPRequestHandler):
    """The REopt API as recorded, except the first results polls are rate limited (#76)."""

    limited = 0  # results polls still to rate limit
    retry_after = "0"
    submit_limited = False

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers["Content-Length"]))
        if _Replay.submit_limited:
            self._limit()
        else:
            self._send(200, b'{"run_uuid": "replayed"}')

    def do_GET(self) -> None:
        if _Replay.limited:
            _Replay.limited -= 1
            self._limit()
        else:
            self._send(200, golden_text("response.json").encode())

    def _limit(self) -> None:
        limit = {"Retry-After": _Replay.retry_after}
        self._send(429, b'{"error": {"code": "OVER_RATE_LIMIT"}}', limit)

    def _send(self, code: int, body: bytes, headers: dict[str, str] | None = None) -> None:
        self.send_response(code)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        pass


@pytest.fixture
def replay(monkeypatch: pytest.MonkeyPatch) -> Iterator[type[_Replay]]:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Replay)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(api, "BASE", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setattr(api, "POLL_SECONDS", 0)
    monkeypatch.setattr(api, "SLOW_POLL_SECONDS", 0)
    for name, value in (("limited", 0), ("retry_after", "0"), ("submit_limited", False)):
        monkeypatch.setattr(_Replay, name, value)
    yield _Replay
    server.shutdown()
    server.server_close()


DEADLINE = api.CALL_SECONDS + 30


def test_rate_limited_polls_wait_instead_of_failing_the_job(replay: type[_Replay]) -> None:
    replay.limited = api.POLL_FAILURES + 1  # past the gateway-blip allowance

    assert api.solve({}, "key", DEADLINE) == golden("response.json")


@pytest.mark.parametrize("blip", [None, b"<html>Bad gateway</html>"], ids=["hang-up", "html"])
def test_a_broken_poll_is_tried_again(
    replay: type[_Replay], monkeypatch: pytest.MonkeyPatch, blip: bytes | None
) -> None:
    answer = replay.do_GET
    broken = api.POLL_FAILURES - 1  # polls still to break

    def do_get(self: _Replay) -> None:
        nonlocal broken
        if not broken:
            return answer(self)
        broken -= 1
        if blip is not None:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(blip)

    monkeypatch.setattr(replay, "do_GET", do_get)
    assert api.solve({}, "key", DEADLINE) == golden("response.json")

    broken = api.POLL_FAILURES
    with pytest.raises(api.ApiError, match=r"no usable answer from developer\.nlr\.gov"):
        api.solve({}, "key", DEADLINE)


@pytest.mark.parametrize(("key", "seconds"), [("personal", 20), ("DEMO_KEY", 60)])
def test_a_personal_key_looks_for_the_result_sooner(
    replay: type[_Replay], monkeypatch: pytest.MonkeyPatch, key: str, seconds: int
) -> None:
    server = api.BASE
    monkeypatch.undo()  # back to the real intervals
    monkeypatch.setattr(api, "BASE", server)
    waits: list[float] = []
    monkeypatch.setattr(api.time, "sleep", waits.append)
    solving = b'{"status": "Optimizing..."}'
    answers = iter([solving, b"<html>Bad gateway</html>", golden_text("response.json").encode()])

    def do_get(self: _Replay) -> None:
        self.send_response(200)
        self.end_headers()
        self.wfile.write(next(answers))

    monkeypatch.setattr(replay, "do_GET", do_get)
    assert api.solve({}, key, api.CALL_SECONDS + 90) == golden("response.json")

    # A broken poll is followed by the long wait, so a short outage does not cost the job.
    assert waits == [seconds, seconds, 60]


@pytest.mark.parametrize("submit", [False, True], ids=["poll", "submit"])
def test_a_rate_limit_that_cannot_be_waited_out_names_the_demo_key_fix(
    replay: type[_Replay], submit: bool
) -> None:
    replay.limited, replay.retry_after, replay.submit_limited = 1, "3600", submit

    with pytest.raises(api.ApiError, match=r"HTTP 429.*DEMO_KEY.*developer\.nlr\.gov/signup"):
        api.solve({}, "DEMO_KEY", DEADLINE)


def test_a_personal_key_is_not_told_to_get_a_key(replay: type[_Replay]) -> None:
    replay.limited, replay.retry_after = 1, "3600"

    with pytest.raises(api.ApiError, match="HTTP 429") as raised:
        api.solve({}, "personal", DEADLINE)
    assert "DEMO_KEY" not in str(raised.value)


LIVE = os.environ.get("GTA_LIVE") == "1" and bool(os.environ.get("NLR_DEVELOPER_API_KEY"))


@pytest.mark.skipif(not LIVE, reason="live API: GTA_LIVE=1 and NLR_DEVELOPER_API_KEY")
def test_live_a_hub_run_matches_the_recording(data_root: Path) -> None:
    """The weekly drift check (#62): one real job with the repo's key, never a merge gate."""
    inputs = golden("onsite_ppa.input.json")
    runner = Runner(data_root, GOLDEN)

    run = runner.wait(runner.start(load_adapter(ADAPTER), "onsite_ppa", inputs))

    assert schema_error(spec_schema("evidence"), run.evidence) is None
    assert run.evidence["activity"]["status"] == "succeeded", run.evidence["activity"]
    result, recorded = run.evidence["entity"]["normalized_result"], golden("onsite_ppa.result.json")
    response = golden("response.json")
    engine = f"API v{response['api_version']}, REopt.jl {response['reopt_version']}"
    assert run.evidence["activity"]["engine"]["version"] == engine
    # Drift worth re-recording for: a size, output or the price more than 5 % from the recording.
    for field in ("pv_kw", "storage_kwh", "year_one_pv_kwh", "implied_ppa_price_per_kwh"):
        assert result[field] == pytest.approx(recorded[field], rel=0.05), field  # pyright: ignore[reportUnknownMemberType]
