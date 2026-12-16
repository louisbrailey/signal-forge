"""Offline tests for retaining valid bars while retrying a transient stage request."""

from __future__ import annotations

import json
from contextlib import nullcontext
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from typing import ClassVar

import pytest
from scripts import massive_paper_recovery as recovery

from signalforge.data.adapters.base import AdapterError
from signalforge.data.adapters.massive import MassiveAdapter

TARGET = date(2026, 12, 15)


class FakeClock(datetime):
    current = datetime(2026, 12, 16, 1, 16, tzinfo=UTC)

    @classmethod
    def now(cls, tz=None):
        assert tz is UTC
        return cls.current


@pytest.fixture
def clock(monkeypatch):
    monkeypatch.setattr(FakeClock, "current", datetime(2026, 12, 16, 1, 16, tzinfo=UTC))
    monkeypatch.setattr(recovery, "datetime", FakeClock)
    monkeypatch.setattr(recovery, "ensure_not_engaged", lambda: None)
    delays = []

    def sleep(seconds):
        delays.append(seconds)
        FakeClock.current += timedelta(seconds=seconds)

    monkeypatch.setattr(recovery.wall_time, "sleep", sleep)
    return delays


def stub_adapter(outcomes):
    class Adapter:
        calls: ClassVar[list[str]] = []

        def fetch_daily_bars(self, symbol, start, end):
            assert start == end == TARGET
            self.calls.append(symbol)
            replies = outcomes.get(symbol, [])
            if replies:
                raise replies.pop(0)
            return [SimpleNamespace(session_date=TARGET)]

        def raw_payload(self, symbol, start, end):
            assert start == end == TARGET
            return f"raw {symbol}"

    return Adapter


def stub_plan(monkeypatch, symbols):
    monkeypatch.setattr(recovery, "read_source", lambda _path: nullcontext())
    monkeypatch.setattr(recovery, "verify_plan", lambda *_args: ({"symbols": symbols}, [], {}))
    monkeypatch.setattr(recovery, "verify_admission", lambda *_args: None)
    return SimpleNamespace(
        target=TARGET,
        source_db=None,
        study_root=None,
        expected_source_sha="fixture",
        adapter_sha256="fixture",
    )


@pytest.mark.parametrize(
    "failure",
    [
        "Massive network request failed",
        "Massive HTTP 429 after 5 attempts",
        "Massive HTTP 503 after 5 attempts",
    ],
)
def test_stage_retries_only_the_failed_symbol_and_retains_successes(clock, monkeypatch, failure):
    args = stub_plan(monkeypatch, ["AAA", "SPY", "ZZZ"])
    adapter = stub_adapter({"AAA": [AdapterError(failure)]})
    packet = recovery.staged_packet(args, adapter)
    assert adapter.calls == ["SPY", "AAA", "AAA", "ZZZ"]
    assert clock == [recovery.TRANSIENT_PAUSE_SECONDS]
    assert packet["payloads"] == {symbol: f"raw {symbol}" for symbol in ["SPY", "AAA", "ZZZ"]}


def test_transient_retry_is_bounded_and_incomplete_packet_is_never_written(
    clock, monkeypatch, tmp_path
):
    args = stub_plan(monkeypatch, ["SPY", "AAA", "ZZZ"])
    failure = "Massive network request failed"
    adapter = stub_adapter({"AAA": [AdapterError(failure) for _ in range(4)]})
    path = tmp_path / "packet.json"
    with pytest.raises(RuntimeError, match="failed for AAA"):
        recovery.write_packet(path, recovery.staged_packet(args, adapter))
    assert adapter.calls == ["SPY", "AAA", "AAA", "AAA"]
    assert clock == [recovery.TRANSIENT_PAUSE_SECONDS] * 2
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("symbol", ["SPY", "AAA"])
@pytest.mark.parametrize(
    "failure",
    ["Massive HTTP 403", "Massive returned unavailable, incomplete, or invalid daily data"],
)
def test_auth_and_malformed_data_stop_without_retries(clock, symbol, failure):
    adapter = stub_adapter({symbol: [AdapterError(failure)]})()
    with pytest.raises(RuntimeError, match=f"failed for {symbol}"):
        recovery.stage_payload(adapter, symbol, TARGET)
    assert adapter.calls == [symbol]
    assert clock == []


def test_staging_deadline_prevents_starting_another_request(clock):
    FakeClock.current = datetime(2026, 12, 16, 2, 21, 52, tzinfo=UTC)
    adapter = stub_adapter({"AAA": [AdapterError("Massive network request failed")]})()
    with pytest.raises(RuntimeError, match="retry window ended"):
        recovery.stage_payload(adapter, "AAA", TARGET)
    FakeClock.current = datetime(2026, 12, 16, 2, 22, tzinfo=UTC)
    with pytest.raises(RuntimeError, match="fetch window ended"):
        recovery.stage_payload(adapter, "AAA", TARGET)
    assert adapter.calls == ["AAA"]
    assert clock == []


def test_spy_publication_has_own_retry_pause_and_deadline(clock):
    adapter = stub_adapter({"SPY": [recovery.PublicationPending("waiting")]})()
    assert recovery.stage_payload(adapter, "SPY", TARGET) == "raw SPY"
    assert clock == [recovery.PUBLICATION_PAUSE_SECONDS]
    FakeClock.current = datetime(2026, 12, 16, 1, 49, tzinfo=UTC)
    expired = stub_adapter({"SPY": [recovery.PublicationPending("waiting")]})()
    with pytest.raises(RuntimeError, match="retry window ended"):
        recovery.stage_payload(expired, "SPY", TARGET)
    assert expired.calls == ["SPY"]
    assert clock == [recovery.PUBLICATION_PAUSE_SECONDS]


@pytest.mark.parametrize(
    "fields, absent, pending",
    [
        ({}, [], True),
        ({"status": "DELAYED"}, ["ticker"], True),
        ({"results": []}, ["ticker", "resultsCount"], True),
        ({}, ["ticker", "resultsCount"], False),
        ({"adjusted": False}, [], False),
        ({"next_url": "next"}, [], False),
        ({"status": "ERROR"}, [], False),
        ({"status": "delayed"}, [], False),
        ({"ticker": "AAA"}, [], False),
        ({"resultsCount": 1}, [], False),
        ({"resultsCount": None, "results": []}, [], False),
        ({"results": None}, [], False),
        ({"results": ["malformed"]}, [], False),
    ],
)
def test_spy_empty_publication_requires_valid_metadata(fields, absent, pending):
    payload = {
        "ticker": "SPY",
        "status": "OK",
        "adjusted": True,
        "resultsCount": 0,
        **fields,
    }
    for key in absent:
        del payload[key]

    class EmptyAdapter:
        def _request(self, _path):
            return json.dumps(payload)

    adapter = recovery.staging_adapter(EmptyAdapter)
    spy = "/v2/aggs/ticker/SPY/range/1/day/current"
    if pending:
        with pytest.raises(recovery.PublicationPending):
            adapter._request(spy)
    else:
        assert json.loads(adapter._request(spy)) == payload
    assert json.loads(adapter._request("/v2/aggs/ticker/AAA/range/1/day/current")) == payload


@pytest.mark.parametrize("wrong_day", [False, True])
def test_spy_nonempty_delayed_response_still_uses_reviewed_decoder(clock, monkeypatch, wrong_day):
    monkeypatch.setattr(
        "signalforge.data.adapters.massive.completed_session_cutoff", lambda: TARGET
    )
    start = datetime.combine(
        TARGET - timedelta(days=2 if wrong_day else 1),
        recovery.time(21),
        recovery.EASTERN,
    )
    raw = json.dumps(
        {
            "adjusted": True,
            "status": "DELAYED",
            "ticker": "SPY",
            "resultsCount": 1,
            "results": [
                {"t": int(start.timestamp() * 1000), "o": 10, "h": 11, "l": 9, "c": 10, "v": 1}
            ],
        }
    )

    class ResponseAdapter(MassiveAdapter):
        def _request(self, _path):
            return raw

    adapter = recovery.staging_adapter(ResponseAdapter)
    if wrong_day:
        with pytest.raises(RuntimeError, match="failed for SPY"):
            recovery.stage_payload(adapter, "SPY", TARGET)
    else:
        assert recovery.stage_payload(adapter, "SPY", TARGET) == raw
    assert clock == []
