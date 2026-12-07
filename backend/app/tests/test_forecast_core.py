"""Unit tests for the pure forecasting rules (no database needed)."""
from datetime import date, timedelta

import pytest

from app.services import forecast_core as fc


def test_week_start_is_monday():
    assert fc.week_start(date(2026, 11, 4)) == date(2026, 11, 2)  # Wednesday -> Monday
    assert fc.week_start(date(2026, 11, 2)) == date(2026, 11, 2)


def test_series_zero_fills_and_excludes_current_week():
    today = date(2026, 11, 4)  # Wednesday; current week starts 2 Nov
    first = date(2026, 10, 7)  # week of 5 Oct
    demand = {
        date(2026, 10, 7): 5,    # week of 5 Oct
        date(2026, 10, 21): 3,   # week of 19 Oct
        date(2026, 11, 3): 99,   # current (incomplete) week -> must be ignored
    }
    weeks, series = fc.build_weekly_series(demand, first, today)
    assert weeks[0] == date(2026, 10, 5)
    assert weeks[-1] == date(2026, 10, 26)  # last complete week
    assert series == [5.0, 0.0, 3.0, 0.0]


def test_series_empty_without_activity_or_complete_week():
    today = date(2026, 11, 4)
    assert fc.build_weekly_series({}, None, today) == ([], [])
    # first activity this week -> no complete week yet
    assert fc.build_weekly_series({}, date(2026, 11, 3), today) == ([], [])


def test_series_is_capped_at_max_weeks():
    today = date(2026, 11, 4)
    weeks, series = fc.build_weekly_series({}, today - timedelta(days=700), today)
    assert len(weeks) == fc.MAX_HISTORY_WEEKS == len(series)


def test_forecast_methods():
    s = [1, 2, 3, 4, 10, 20, 30, 40]
    assert fc.forecast_next(s, "naive", 2) == [40, 40]
    assert fc.forecast_next(s, "moving_average", 2) == [25.0, 25.0]
    assert fc.forecast_next(s, "seasonal_naive", 5) == [10, 20, 30, 40, 10]


def test_insufficient_history_gives_no_forecast():
    result = fc.make_forecast([5.0] * (fc.MIN_HISTORY_WEEKS - 1))
    assert result["status"] == "insufficient_history"
    assert "weekly" not in result


def test_constant_demand_has_zero_error():
    result = fc.make_forecast([10.0] * 12, horizon=4)
    assert result["status"] == "ok"
    assert result["weekly"] == [10.0] * 4
    assert all(m["mae"] == 0 for m in result["metrics"])
    assert result["method"] == "moving_average"  # ties go to moving average


def test_backtest_metrics_hand_checked():
    # 8 weeks -> test_weeks = 4. Naive one-step errors on the last 4 weeks:
    s = [10, 10, 10, 10, 12, 8, 8, 14]
    m = fc.backtest(s, "naive")
    # predictions 10,12,8,8 vs actual 12,8,8,14 -> abs errors 2,4,0,6 -> MAE 3.0
    assert m["mae"] == 3.0
    assert m["wape"] == round(12 / 42, 3)
    assert m["test_weeks"] == 4


def test_wape_none_when_no_demand():
    m = fc.backtest([0.0] * 10, "moving_average")
    assert m["wape"] is None and m["mae"] == 0


def test_seasonal_naive_only_considered_with_enough_history():
    short = fc.make_forecast([5.0] * 10)
    assert [m["method"] for m in short["metrics"]] == ["moving_average", "naive"]
    long = fc.make_forecast([5.0] * 12)
    assert "seasonal_naive" in [m["method"] for m in long["metrics"]]


def test_seasonal_pattern_is_picked_over_flat_average():
    s = [2, 2, 2, 20] * 5  # strong 4-week pattern
    result = fc.make_forecast(s, horizon=4)
    assert result["method"] == "seasonal_naive"
    assert result["weekly"] == [2, 2, 2, 20]


def test_project_stock_and_days_until():
    assert fc.project_stock(30, [14, 14, 14]) == [16.0, 2.0, -12.0]
    # 30 on hand, 14/week, minimum 10 -> crosses min after 7 + 7*(6/14) = 10 days
    assert fc.days_until_below(30, 10, [14, 14, 14]) == 10.0
    # reaches zero at 7*(2 + 2/14) = 15.0 days... 30/14 weeks = 15 days
    assert fc.days_until_below(30, 0, [14, 14, 14], strict=False) == 15.0
    assert fc.days_until_below(30, 10, [1, 1, 1]) is None       # not within horizon
    assert fc.days_until_below(5, 10, [14]) == 0.0              # already below minimum
    assert fc.days_until_below(0, 0, [14], strict=False) == 0.0  # already at zero
    assert fc.days_until_below(5, 5, [0, 0]) is None             # exactly at min, no demand


def test_demand_over_days():
    assert fc.demand_over_days([14, 7], 7) == 14
    assert fc.demand_over_days([14, 7], 10.5) == 14 + 3.5 * 7 / 7
    assert fc.demand_over_days([14], 0) == 0


def test_reorder_advice_with_forecast():
    # lead-time demand 10, min 5 -> reorder point 15; on hand 12 <= 15 -> order
    # order-up-to = 30 + 10 = 40 -> qty = 28
    r = fc.reorder_advice(on_hand=12, min_stock=5, target_stock=30, lead_time_demand=10, lead_time_days=7)
    assert r["basis"] == "forecast" and r["recommended"] is True
    assert r["reorder_point"] == 15.0 and r["order_up_to"] == 40.0
    assert r["suggested_quantity"] == 28
    assert r["simple_rule_quantity"] == 18  # dashboard rule: 30 - 12


def test_reorder_advice_not_needed_and_rounding():
    r = fc.reorder_advice(on_hand=50, min_stock=5, target_stock=30, lead_time_demand=10, lead_time_days=7)
    assert r["recommended"] is False and r["suggested_quantity"] == 0
    r = fc.reorder_advice(on_hand=3, min_stock=5, target_stock=30, lead_time_demand=10.2, lead_time_days=7)
    assert r["suggested_quantity"] == 38  # ceil(40.2 - 3) = 38


def test_reorder_advice_simple_fallback_matches_dashboard_example():
    # Guide example: target 30, on hand 3, below minimum -> 27
    r = fc.reorder_advice(on_hand=3, min_stock=10, target_stock=30, lead_time_demand=None, lead_time_days=7)
    assert r["basis"] == "simple_rule" and r["suggested_quantity"] == 27 and r["recommended"] is True
    ok = fc.reorder_advice(on_hand=20, min_stock=10, target_stock=30, lead_time_demand=None, lead_time_days=7)
    assert ok["recommended"] is False


def test_risk_classification():
    c = fc.classify_risk
    assert c(0, 5, 0, 0, 7, True)["level"] == "critical"
    assert c(3, 5, 0, 10, 7, True)["level"] == "high"            # below minimum
    assert c(20, 5, 12, 5, 7, True)["level"] == "high"           # runs out within lead time
    assert c(20, 5, 15, 40, 7, True)["level"] == "medium"        # <= 7 + 14 days to minimum
    assert c(20, 5, 60, None, 7, True)["level"] == "low"
    assert c(20, 5, None, None, 7, False)["level"] == "unknown"  # no history, above minimum
    assert c(3, 5, 0, None, 7, False)["level"] == "high"         # no history but below minimum
    assert all(c(20, 5, 15, 40, 7, True)["reasons"])


def test_no_demand_means_low_risk():
    result = fc.make_forecast([0.0] * 10, horizon=12)
    weekly = result["weekly"]
    assert fc.days_until_below(20, 5, weekly) is None
    assert fc.classify_risk(20, 5, None, None, 7, True)["level"] == "low"
