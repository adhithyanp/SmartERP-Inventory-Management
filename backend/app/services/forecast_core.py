"""Pure-Python demand forecasting and stock projection.

No database and no third-party imports, so every rule here is easy to unit-test.
The database glue lives in forecast_service.py.

Design rules (from the project plan):
  * Only transparent baselines: naive, moving average, seasonal naive.
  * Models are backtested on held-out recent weeks (MAE / WAPE) and the one with
    the lowest MAE is used. A complex model is never chosen just for being "AI".
  * A forecast is only produced when there is enough history.
  * Demand = outbound `delivery` movements only (adjustments are not demand).
  * Incoming purchase receipts are assumed to be 0 until a purchase module exists.
"""
from __future__ import annotations

import math
from datetime import date, timedelta

MIN_HISTORY_WEEKS = 8      # fewer complete weeks than this -> no forecast
MAX_HISTORY_WEEKS = 26     # look back at most half a year
MA_WINDOW = 4              # moving-average window (weeks)
SEASON_LENGTH = 4          # seasonal-naive season (weeks, i.e. a ~monthly pattern)
SEASONAL_MIN_WEEKS = 12    # seasonal naive only compared when history is this long
MIN_TEST_WEEKS = 4         # weeks held out for the backtest
PROJECTION_WEEKS = 12      # how far ahead stock is projected / risk is assessed
REVIEW_BUFFER_DAYS = 14    # "medium" risk = falls below minimum within lead time + this

METHODS = ("moving_average", "naive", "seasonal_naive")
METHOD_LABELS = {
    "moving_average": f"Moving average ({MA_WINDOW} weeks)",
    "naive": "Naive (last week repeats)",
    "seasonal_naive": f"Seasonal naive ({SEASON_LENGTH}-week pattern)",
}


# ---------------------------------------------------------------- history
def week_start(d: date) -> date:
    """Monday of the week containing d."""
    return d - timedelta(days=d.weekday())


def build_weekly_series(
    daily_demand: dict[date, float],
    first_activity: date | None,
    today: date,
    max_weeks: int = MAX_HISTORY_WEEKS,
) -> tuple[list[date], list[float]]:
    """Weekly demand (Monday-start) over COMPLETE weeks only.

    The series starts at the week of the product's first stock movement (so weeks
    with genuinely zero demand count as zero) and ends with the last complete week.
    The current, unfinished week is excluded because it would look like a demand drop.
    """
    if first_activity is None:
        return [], []
    last_complete = week_start(today) - timedelta(days=7)
    first = week_start(first_activity)
    if first > last_complete:
        return [], []
    start = max(first, last_complete - timedelta(days=7 * (max_weeks - 1)))
    weeks: list[date] = []
    w = start
    while w <= last_complete:
        weeks.append(w)
        w += timedelta(days=7)
    totals = {w: 0.0 for w in weeks}
    for d, qty in daily_demand.items():
        ws = week_start(d)
        if ws in totals:
            totals[ws] += float(qty)
    return weeks, [totals[w] for w in weeks]


# ---------------------------------------------------------------- forecasting
def forecast_next(series: list[float], method: str, horizon: int) -> list[float]:
    """Forecast `horizon` future weeks from `series`."""
    if not series:
        raise ValueError("series is empty")
    if method == "naive":
        return [series[-1]] * horizon
    if method == "moving_average":
        window = series[-MA_WINDOW:]
        return [sum(window) / len(window)] * horizon
    if method == "seasonal_naive":
        if len(series) < SEASON_LENGTH:
            return [series[-1]] * horizon
        last_season = series[-SEASON_LENGTH:]
        return [last_season[h % SEASON_LENGTH] for h in range(horizon)]
    raise ValueError(f"unknown method: {method}")


def backtest(series: list[float], method: str) -> dict:
    """Rolling one-week-ahead backtest over the most recent weeks.

    For each held-out week t the model only sees weeks before t.
    MAE  = mean absolute error (units/week)
    WAPE = sum |error| / sum actual   (None when actual demand is all zero)
    """
    n = len(series)
    test_weeks = max(MIN_TEST_WEEKS, n // 4)
    abs_errors: list[float] = []
    actuals: list[float] = []
    for t in range(n - test_weeks, n):
        predicted = forecast_next(series[:t], method, 1)[0]
        abs_errors.append(abs(series[t] - predicted))
        actuals.append(series[t])
    mae = sum(abs_errors) / len(abs_errors)
    total_actual = sum(actuals)
    wape = (sum(abs_errors) / total_actual) if total_actual > 0 else None
    return {
        "method": method,
        "label": METHOD_LABELS[method],
        "mae": round(mae, 2),
        "wape": round(wape, 3) if wape is not None else None,
        "test_weeks": test_weeks,
    }


def make_forecast(series: list[float], horizon: int = PROJECTION_WEEKS) -> dict:
    """Backtest the baselines, pick the lowest-MAE one, forecast `horizon` weeks."""
    if len(series) < MIN_HISTORY_WEEKS:
        return {
            "status": "insufficient_history",
            "history_weeks": len(series),
            "min_required_weeks": MIN_HISTORY_WEEKS,
        }
    candidates = [m for m in METHODS if m != "seasonal_naive" or len(series) >= SEASONAL_MIN_WEEKS]
    metrics = [backtest(series, m) for m in candidates]
    # min() keeps the earliest candidate on ties -> moving average wins ties.
    best = min(metrics, key=lambda m: m["mae"])
    weekly = forecast_next(series, best["method"], horizon)
    mae = best["mae"]
    return {
        "status": "ok",
        "history_weeks": len(series),
        "method": best["method"],
        "method_label": best["label"],
        "weekly": weekly,
        "lower": [max(0.0, f - mae) for f in weekly],
        "upper": [f + mae for f in weekly],
        "metrics": metrics,
    }


# ---------------------------------------------------------------- projection
def project_stock(on_hand: float, weekly_forecast: list[float]) -> list[float]:
    """Projected balance at the END of each 7-day period starting today.

    Incoming purchase receipts are assumed to be 0. A negative value means the
    forecast demand would exceed stock (unmet demand), not a physical balance.
    """
    balance = float(on_hand)
    out = []
    for f in weekly_forecast:
        balance -= f
        out.append(round(balance, 1))
    return out


def days_until_below(
    on_hand: float, threshold: float, weekly_forecast: list[float], strict: bool = True
) -> float | None:
    """Days from today until the projected balance first reaches `threshold`.

    0.0 if it is already there; None if it does not happen inside the forecast.
    strict=True  -> "already" means on_hand <  threshold (used for minimum stock)
    strict=False -> "already" means on_hand <= threshold (used for zero stock)
    Demand is spread evenly inside each 7-day period.
    """
    already = on_hand < threshold if strict else on_hand <= threshold
    if already:
        return 0.0
    balance = float(on_hand)
    for k, f in enumerate(weekly_forecast):
        if f > 0 and balance - f <= threshold:
            return round(7 * (k + (balance - threshold) / f), 1)
        balance -= f
    return None


def demand_over_days(weekly_forecast: list[float], days: float) -> float:
    """Expected demand over the next `days` days (7-day periods, even spread)."""
    remaining = float(days)
    total = 0.0
    for f in weekly_forecast:
        if remaining <= 0:
            break
        take = min(7.0, remaining)
        total += f * take / 7.0
        remaining -= take
    return total


# ---------------------------------------------------------------- advice
def reorder_advice(
    on_hand: float,
    min_stock: int,
    target_stock: int,
    lead_time_demand: float | None,
    lead_time_days: int,
    incoming: float = 0.0,
) -> dict:
    """Explainable reorder suggestion.

    With a forecast (lead_time_demand is a number):
        reorder point  = demand during lead time + minimum stock (used as safety stock)
        order-up-to    = target stock + demand during lead time
        order when (on_hand + incoming) <= reorder point
        suggested qty  = ceil(order-up-to - (on_hand + incoming))
    Without a forecast (lead_time_demand is None) it falls back to the simple rule
    used by the dashboard: order when below minimum, qty = target - on_hand.
    """
    position = float(on_hand) + float(incoming)
    simple_qty = max(0, target_stock - int(math.floor(on_hand)))
    if lead_time_demand is None:
        needs = min_stock > 0 and on_hand < min_stock
        qty = simple_qty if needs else 0
        return {
            "basis": "simple_rule",
            "recommended": needs and qty > 0,
            "suggested_quantity": qty,
            "simple_rule_quantity": simple_qty,
            "lead_time_days": lead_time_days,
            "lead_time_demand": None,
            "safety_stock": min_stock,
            "reorder_point": None,
            "order_up_to": None,
            "explanation": (
                "Not enough sales history for a forecast, so the simple rule is used: "
                f"order when on-hand ({on_hand:g}) is below minimum ({min_stock}); "
                f"quantity = target ({target_stock}) - on-hand."
            ),
        }
    reorder_point = lead_time_demand + min_stock
    order_up_to = target_stock + lead_time_demand
    needs = position <= reorder_point
    qty = int(math.ceil(max(0.0, order_up_to - position))) if needs else 0
    return {
        "basis": "forecast",
        "recommended": needs and qty > 0,
        "suggested_quantity": qty,
        "simple_rule_quantity": simple_qty,
        "lead_time_days": lead_time_days,
        "lead_time_demand": round(lead_time_demand, 1),
        "safety_stock": min_stock,
        "reorder_point": round(reorder_point, 1),
        "order_up_to": round(order_up_to, 1),
        "explanation": (
            f"Expected demand over the {lead_time_days}-day lead time is {lead_time_demand:.1f}. "
            f"Reorder point = {lead_time_demand:.1f} + minimum stock {min_stock} = {reorder_point:.1f}. "
            f"On-hand + incoming is {position:g}, so "
            + (
                f"order up to target {target_stock} + lead-time demand = {order_up_to:.1f}: "
                f"suggested quantity {qty}."
                if needs
                else "no order is needed yet."
            )
        ),
    }


def classify_risk(
    on_hand: float,
    min_stock: int,
    days_to_min: float | None,
    days_to_zero: float | None,
    lead_time_days: int,
    has_forecast: bool,
) -> dict:
    """Risk level plus the human-readable reasons behind it."""
    reasons: list[str] = []
    if on_hand <= 0:
        return {"level": "critical", "reasons": ["Out of stock right now."]}
    if min_stock > 0 and on_hand < min_stock:
        reasons.append(f"On-hand {on_hand:g} is below the minimum stock of {min_stock}.")
        level = "high"
    else:
        level = "low"
    if not has_forecast:
        if level == "low":
            return {
                "level": "unknown",
                "reasons": ["Not enough sales history to project stock; stock is currently above minimum."],
            }
        reasons.append("No forecast available (not enough history).")
        return {"level": level, "reasons": reasons}
    if days_to_zero is not None and days_to_zero <= lead_time_days:
        reasons.append(
            f"Projected to run out in about {days_to_zero:g} days, which is within the "
            f"{lead_time_days}-day supplier lead time."
        )
        level = "high"
    elif level == "low" and days_to_min is not None and days_to_min <= lead_time_days + REVIEW_BUFFER_DAYS:
        reasons.append(
            f"Projected to fall below minimum stock in about {days_to_min:g} days "
            f"(lead time {lead_time_days} days + {REVIEW_BUFFER_DAYS}-day review buffer)."
        )
        level = "medium"
    if not reasons:
        reasons.append("Stock is projected to stay above minimum for the foreseeable horizon.")
    return {"level": level, "reasons": reasons}


RISK_ORDER = {"critical": 0, "high": 1, "medium": 2, "unknown": 3, "low": 4}
