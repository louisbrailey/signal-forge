"""Offline provider contract tests; no paid credentials required."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import httpx
import pytest

from signalforge.data.adapters import massive as massive_module
from signalforge.data.adapters.base import AdapterError, FeedType, LatencyCategory
from signalforge.data.adapters.massive import MassiveAdapter
from signalforge.killswitch import KillSwitchEngaged, get_kill_switch


@pytest.fixture(autouse=True)
def _no_real_sleeping(monkeypatch: pytest.MonkeyPatch) -> None:
    """The adapter backs off (1.5/3/6/12 s) before retrying a retryable status.
    That is right in production and ruinous offline: ``test_errors[429|500]``
    would wait the full 22.5 s for a rate limit that does not exist here.

    Patch ``_sleep`` itself, NOT ``time.sleep``. The backoff is a chunked wait
    driven by ``time.monotonic()`` (so the kill switch stays responsive), and
    neutering ``time.sleep`` alone converts it into a busy-spin of exactly the
    same duration -- slower, not faster."""
    monkeypatch.setattr(massive_module.MassiveAdapter, "_sleep", lambda self, _s: None)


START = date(2024, 1, 2)
PAYLOAD = {
    "status": "OK",
    "adjusted": True,
    "results": [{"t": 1704171600000, "o": 100, "h": 102, "l": 99, "c": 101, "v": 5000}],
}


def adapter(payload=PAYLOAD, status=200):
    def handler(request):
        assert request.url.host == "api.massive.com"
        assert "apiKey" not in request.url.params
        return httpx.Response(status, json=payload)

    transport = httpx.MockTransport(handler)
    return MassiveAdapter("test-placeholder", client=httpx.Client(transport=transport))


def test_completed_bars_and_cached_raw():
    a = adapter()
    bars = a.fetch_daily_bars("SPY", START, START)
    assert bars[0].close == 101
    assert bars[0].provenance.latency_category == LatencyCategory.END_OF_DAY
    assert a.raw_payload("SPY", START, START)
    # daily (END_OF_DAY) + intraday historical aggregates (DELAYED, never live).
    # The intraday capability exists only so the research backfill can run; see
    # tests/data/test_intraday_backfill.py for its contract.
    caps = {c.feed_type: c.latency_category for c in a.capabilities}
    assert caps == {
        FeedType.BAR_DAILY: LatencyCategory.END_OF_DAY,
        FeedType.BAR_INTRADAY: LatencyCategory.DELAYED,
    }
    assert not any(c.latency_category.is_live for c in a.capabilities)


@pytest.mark.parametrize("status", [401, 403, 429, 500])
def test_errors(status):
    with pytest.raises(AdapterError) as exc:
        adapter(status=status).fetch_daily_bars("SPY", START, START)
    assert exc.value.rate_limited == (status == 429)
    assert "test-placeholder" not in str(exc.value)


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {**PAYLOAD, "next_url": "https://example.com"},
        {**PAYLOAD, "adjusted": False},
        {**PAYLOAD, "results": []},
    ],
)
def test_incomplete_data_rejected(payload):
    with pytest.raises(AdapterError):
        adapter(payload).fetch_daily_bars("SPY", START, START)


def test_no_key_and_kill_switch():
    with pytest.raises(AdapterError, match="key missing"):
        MassiveAdapter("").fetch_daily_bars("SPY", START, START)
    get_kill_switch().engage("test")
    with pytest.raises(KillSwitchEngaged):
        adapter().fetch_daily_bars("SPY", START, START)


def test_completed_session_cutoff_includes_today_only_after_the_eod_cutoff() -> None:
    """Before 17:30 ET the current session's bar is not requested (it may be
    incomplete); from 17:30 ET the closed bar for today IS requested, so the
    17:30 EOD job makes /ops "daily bars current" true the same day."""
    from datetime import UTC, datetime
    from zoneinfo import ZoneInfo

    from signalforge.data.adapters.massive import completed_session_cutoff

    et = ZoneInfo("America/New_York")
    before = datetime(2026, 9, 9, 17, 29, tzinfo=et)
    after = datetime(2026, 9, 9, 17, 30, tzinfo=et)
    assert completed_session_cutoff(before) == date(2026, 9, 8)
    assert completed_session_cutoff(after) == date(2026, 9, 9)
    # UTC input is converted (22:00 UTC on 09-09 is 18:00 ET)
    assert completed_session_cutoff(datetime(2026, 9, 9, 22, 0, tzinfo=UTC)) == date(2026, 9, 9)


def test_daily_off_calendar_bar_is_excluded_and_raw_payload_is_preserved():
    friday, saturday = date(2024, 1, 5), date(2024, 1, 6)
    rows = [
        {
            **PAYLOAD["results"][0],
            "t": int(
                datetime(
                    day.year, day.month, day.day, tzinfo=ZoneInfo("America/New_York")
                ).timestamp()
                * 1000
            ),
        }
        for day in (friday, saturday)
    ]
    client = adapter({**PAYLOAD, "results": rows})
    bars = client.fetch_daily_bars("META", friday, saturday)
    assert [bar.session_date for bar in bars] == [friday]
    assert str(rows[1]["t"]) in client.raw_payload("META", friday, saturday)


def test_extended_session_cutoff_waits_for_evening_publication():
    from signalforge.data.adapters.massive import completed_session_cutoff

    et = ZoneInfo("America/New_York")
    assert completed_session_cutoff(datetime(2026, 12, 7, 20, 14, tzinfo=et)) == date(2026, 12, 6)
    assert completed_session_cutoff(datetime(2026, 12, 7, 20, 15, tzinfo=et)) == date(2026, 12, 7)


def test_mixed_trade_date_daily_bars_preserve_original_payload(monkeypatch):
    friday, monday = date(2026, 12, 4), date(2026, 12, 7)
    monkeypatch.setattr(massive_module, "completed_session_cutoff", lambda: monday)
    et = ZoneInfo("America/New_York")
    friday_midnight = int(datetime(2026, 12, 4, tzinfo=et).timestamp() * 1000)
    sunday_overnight = int(datetime(2026, 12, 6, 21, tzinfo=et).timestamp() * 1000)
    rows = [{**PAYLOAD["results"][0], "t": stamp} for stamp in (friday_midnight, sunday_overnight)]
    client = adapter({**PAYLOAD, "results": rows})
    assert [bar.session_date for bar in client.fetch_daily_bars("SPY", friday, monday)] == [
        friday,
        monday,
    ]
    assert str(sunday_overnight) in client.raw_payload("SPY", friday, monday)


def test_overnight_timestamp_cannot_move_a_bar_outside_the_requested_range(monkeypatch):
    sunday = date(2026, 12, 6)
    monkeypatch.setattr(massive_module, "completed_session_cutoff", lambda: sunday)
    stamp = int(datetime(2026, 12, 6, 21, tzinfo=ZoneInfo("America/New_York")).timestamp() * 1000)
    client = adapter({**PAYLOAD, "results": [{**PAYLOAD["results"][0], "t": stamp}]})
    with pytest.raises(AdapterError):
        client.fetch_daily_bars("SPY", sunday, sunday)
