"""Generate CLEARLY LABELLED synthetic stock history for development and demos.

Pure Python (no database). Every event it produces gets a reference starting with
"SYNTH-" so it can always be told apart from real records and removed again.
Stock never goes negative: deliveries are capped at the simulated balance.
"""
import math
import random
from datetime import date, datetime, time, timedelta, timezone

from app.services.forecast_core import week_start

HISTORY_WEEKS = 20

# base = average units delivered per week; the generator adds a gentle 4-week pattern and noise.
# stop_restock_weeks = no restocking in the last N weeks (so some products drift towards low stock).
CONFIG = {
    "LAP-001": dict(base=4, opening=40, reorder_level=12, restock_to=30, stop_restock_weeks=4),
    "PHN-001": dict(base=12, opening=80, reorder_level=25, restock_to=60, stop_restock_weeks=0),
    "ACC-001": dict(base=40, opening=240, reorder_level=70, restock_to=200, stop_restock_weeks=0),
    "ACC-002": dict(base=10, opening=70, reorder_level=20, restock_to=80, stop_restock_weeks=6),
    "MON-001": dict(base=5, opening=30, reorder_level=10, restock_to=25, stop_restock_weeks=2),
}


def _at(d: date, rng: random.Random, hour_from: int = 9, hour_to: int = 17) -> datetime:
    return datetime.combine(
        d, time(rng.randint(hour_from, hour_to), rng.randint(0, 59)), tzinfo=timezone.utc
    )


def simulate_product(sku: str, cfg: dict, today: date, rng: random.Random) -> list[dict]:
    start = week_start(today) - timedelta(days=7 * HISTORY_WEEKS)
    yesterday = today - timedelta(days=1)
    total_weeks = (yesterday - start).days // 7 + 1

    events = [
        {"sku": sku, "when": _at(start, rng, 8, 8), "type": "receipt", "qty": cfg["opening"], "reference": "SYNTH-OPEN"}
    ]
    balance = cfg["opening"]
    pending_restock = 0
    plan: dict[date, int] = {}

    d = start
    while d <= yesterday:
        week_idx = (d - start).days // 7
        if d.weekday() == 0:  # plan this week's deliveries
            factor = 1 + 0.25 * math.sin(2 * math.pi * week_idx / 4)
            units = max(0, round(rng.gauss(cfg["base"] * factor, cfg["base"] * 0.15)))
            days = rng.sample(range(6), 3)  # Mon-Sat
            for _ in range(units):
                day = d + timedelta(days=rng.choice(days))
                plan[day] = plan.get(day, 0) + 1
        if d.weekday() == 1 and pending_restock > 0:  # supplier delivers on Tuesdays
            events.append(
                {"sku": sku, "when": _at(d, rng, 9, 11), "type": "receipt", "qty": pending_restock, "reference": "SYNTH-RESTOCK"}
            )
            balance += pending_restock
            pending_restock = 0
        qty = min(plan.get(d, 0), balance)
        if qty > 0:
            events.append(
                {"sku": sku, "when": _at(d, rng, 12, 17), "type": "delivery", "qty": -qty, "reference": "SYNTH-SALE"}
            )
            balance -= qty
        if (
            d.weekday() == 6
            and pending_restock == 0
            and balance < cfg["reorder_level"]
            and week_idx < total_weeks - cfg["stop_restock_weeks"]
        ):
            pending_restock = cfg["restock_to"] - balance
        d += timedelta(days=1)
    return events


def generate_history(today: date, seed: int = 42) -> list[dict]:
    """All synthetic events for every configured SKU, sorted by time. Deterministic for a given seed."""
    rng = random.Random(seed)
    events: list[dict] = []
    for sku, cfg in CONFIG.items():
        events.extend(simulate_product(sku, cfg, today, rng))
    events.sort(key=lambda e: e["when"])
    return events


def final_balances(events: list[dict]) -> dict[str, int]:
    out: dict[str, int] = {}
    for e in events:
        out[e["sku"]] = out.get(e["sku"], 0) + e["qty"]
    return out
