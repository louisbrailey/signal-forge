"""Check that assigning reports to systemd preserves the other worker jobs."""

from types import SimpleNamespace

import pytest
from scripts.paper_report_worker import without_report_jobs


def test_only_the_jobs_owned_by_the_report_timer_are_removed():
    scan, context, crypto, briefing, health = (
        SimpleNamespace(name=name)
        for name in (
            "daily_eod_update",
            "market_context",
            "crypto_hourly_paper",
            "daily_briefing",
            "strategy_health",
        )
    )
    result = without_report_jobs([scan, context, crypto, briefing, health])
    assert len(result) == 3
    assert all(
        actual is expected for actual, expected in zip(result, [scan, crypto, health], strict=True)
    )


@pytest.mark.parametrize(
    "names", [[], ["daily_briefing"], ["daily_briefing", "market_context", "market_context"]]
)
def test_missing_or_duplicate_report_jobs_are_refused(names):
    with pytest.raises(ValueError, match="Pinned report job definitions"):
        without_report_jobs([SimpleNamespace(name=name) for name in names])
