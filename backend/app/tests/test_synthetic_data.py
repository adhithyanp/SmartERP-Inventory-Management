"""The synthetic generator must be labelled, deterministic and never drive stock negative."""
from collections import defaultdict
from datetime import date

from app.services import synthetic_data as sd

TODAY = date(2026, 11, 3)


def test_all_events_are_labelled_and_in_the_past():
    events = sd.generate_history(TODAY)
    assert events and all(e["reference"].startswith("SYNTH-") for e in events)
    assert all(e["when"].date() < TODAY for e in events)  # nothing dated today or later


def test_balance_never_negative_in_time_order():
    balance = defaultdict(int)
    for e in sd.generate_history(TODAY):
        balance[e["sku"]] += e["qty"]
        assert balance[e["sku"]] >= 0, f"{e['sku']} went negative at {e['when']}"


def test_deterministic_for_same_seed_and_different_for_other_seed():
    a = sd.generate_history(TODAY, seed=1)
    assert a == sd.generate_history(TODAY, seed=1)
    assert a != sd.generate_history(TODAY, seed=2)


def test_enough_history_for_forecasting():
    from app.services import forecast_core as fc

    daily = defaultdict(lambda: defaultdict(float))
    first = {}
    for e in sd.generate_history(TODAY):
        first.setdefault(e["sku"], e["when"].date())
        if e["type"] == "delivery":
            daily[e["sku"]][e["when"].date()] += -e["qty"]
    for sku in sd.CONFIG:
        _, series = fc.build_weekly_series(daily[sku], first[sku], TODAY)
        assert len(series) >= fc.MIN_HISTORY_WEEKS
        assert fc.make_forecast(series)["status"] == "ok"
