"""LLM Intelligence & Predictive Stock Sourcing Service for SmartERP.

Design Rules (per the Project Plan & Industrial Standards):
  1. Statistical & Time-Series Engines calculate exact numbers (demand, bounds, MAE, stockout dates).
  2. The LLM converts verified calculations into plain-language executive briefings,
     supplier negotiation strategies, and risk mitigation advice.
  3. LLMs NEVER calculate inventory numbers directly (to prevent hallucinations).
  4. Supports OpenAI (gpt-4o-mini), Google Gemini, local Ollama (llama3),
     and provides an immediate built-in offline Expert Copilot if no API key is provided.
"""
from datetime import datetime, timezone
import json
import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger("smarterp.llm")


def _build_prompt_payload(forecast_data: dict) -> dict:
    """Format numerical backend analytics into a structured LLM prompt context."""
    product = forecast_data.get("product", {})
    on_hand = forecast_data.get("on_hand", 0)
    min_stock = forecast_data.get("min_stock", 0)
    target_stock = forecast_data.get("target_stock", 0)
    days_to_min = forecast_data.get("days_to_min")
    days_to_zero = forecast_data.get("days_to_zero")
    risk = forecast_data.get("risk", {})
    reorder = forecast_data.get("reorder", {})
    forecast = forecast_data.get("forecast", {})
    suppliers = forecast_data.get("suppliers", [])

    weekly_units = [p.get("units") for p in forecast.get("periods", [])[:4]]
    total_4w = sum(weekly_units) if weekly_units else 0

    return {
        "sku": product.get("sku"),
        "name": product.get("name"),
        "category": product.get("category"),
        "on_hand": on_hand,
        "min_stock": min_stock,
        "target_stock": target_stock,
        "risk_level": risk.get("level", "unknown").upper(),
        "risk_reasons": risk.get("reasons", []),
        "days_to_min": days_to_min,
        "days_to_zero": days_to_zero,
        "forecast_method": forecast.get("method_label", "Statistical baseline"),
        "forecast_status": forecast.get("status"),
        "expected_demand_next_4_weeks": total_4w,
        "weekly_breakdown": weekly_units,
        "reorder_recommended": reorder.get("recommended", False),
        "suggested_quantity": reorder.get("suggested_quantity", 0),
        "lead_time_days": reorder.get("lead_time_days", 7),
        "lead_time_demand": reorder.get("lead_time_demand"),
        "reorder_point": reorder.get("reorder_point"),
        "order_up_to": reorder.get("order_up_to"),
        "suppliers": [f"{s.get('name')} ({s.get('lead_time_days')}d lead time)" for s in suppliers],
    }


def _local_expert_briefing(context: dict) -> dict:
    """Built-in Local Copilot: Generates structured executive briefings without cloud API keys."""
    sku = context["sku"]
    name = context["name"]
    level = context["risk_level"]
    on_hand = context["on_hand"]
    min_stock = context["min_stock"]
    target_stock = context["target_stock"]
    days_to_min = context["days_to_min"]
    days_to_zero = context["days_to_zero"]
    lead_time = context["lead_time_days"]
    suggested_qty = context["suggested_quantity"]
    reorder_rec = context["reorder_recommended"]
    method = context["forecast_method"]
    suppliers = context["suppliers"]

    # 1. Headline
    if level == "CRITICAL":
        headline = f"CRITICAL STOCKOUT: {name} ({sku}) is currently completely out of stock (0 on hand). Immediate expedited purchase order needed."
    elif level == "HIGH":
        if days_to_zero is not None and days_to_zero <= lead_time:
            headline = f"HIGH RISK OF STOCKOUT in ~{days_to_zero} days. Stock will be depleted BEFORE typical supplier replenishment ({lead_time} days lead time)."
        else:
            headline = f"HIGH RISK: {name} is below safety threshold ({on_hand} available vs {min_stock} min stock). Restocking required."
    elif level == "MEDIUM":
        headline = f"MEDIUM ATTENTION: Inventory is healthy today ({on_hand} units), but forecast predicts crossing minimum threshold in ~{days_to_min} days."
    elif level == "LOW":
        headline = f"STABLE & OPTIMAL: {name} has healthy stock ({on_hand} units). Projected to remain above safety threshold across the forecast horizon."
    else:
        headline = f"MONITORING: Not enough sales history to produce a machine forecast. Stock is currently {on_hand} units."

    # 2. Demand Analysis
    if context["forecast_status"] == "ok":
        demand_analysis = (
            f"Demand is projected using {method}. Expected consumption over the next 4 weeks is approximately "
            f"{context['expected_demand_next_4_weeks']} units (weekly run rate: {context['weekly_breakdown']}). "
            f"Expected demand during the {lead_time}-day supplier delivery window is {context.get('lead_time_demand', 0):.1f} units."
        )
    else:
        demand_analysis = (
            f"Deliveries have not reached the minimum 8 complete weeks needed for statistical time-series forecasting. "
            f"Inventory decisions currently rely on threshold buffers (min stock: {min_stock}, target: {target_stock})."
        )

    # 3. Timeline & Depletion Window
    if days_to_zero is not None and days_to_zero > 0:
        stockout_note = f"Depletes to 0 in ~{days_to_zero} days."
    elif on_hand <= 0:
        stockout_note = "Stock is currently zero."
    else:
        stockout_note = "Does not reach zero within the 12-week horizon."

    if days_to_min is not None and days_to_min > 0:
        min_note = f"Falls below safety stock ({min_stock} units) in ~{days_to_min} days."
    elif on_hand < min_stock:
        min_note = f"Currently below minimum stock by {max(0, min_stock - on_hand)} units."
    else:
        min_note = "Expected to stay above safety stock."

    depletion_timeline = f"{min_note} {stockout_note} Supplier fulfillment takes {lead_time} days."

    # 4. Sourcing & Procurement Advice
    if reorder_rec:
        supplier_list = ", ".join(suppliers) if suppliers else "active suppliers"
        procurement_advice = (
            f"RECOMMENDATION: Place a Purchase Order for {suggested_qty} units up to target inventory of {target_stock}. "
            f"Reorder point trigger is {context.get('reorder_point', min_stock)} units. "
            f"Recommended supplier partners: {supplier_list}. "
            f"Consider ordering from Big Company vendors in the B2B portal if bulk discount terms apply."
        )
    else:
        procurement_advice = (
            f"NO ACTION NEEDED TODAY: Current position of {on_hand} units is sufficient to cover lead-time demand ({context.get('lead_time_demand', 0):.1f} units) "
            f"and safety buffers. Revisit next cycle."
        )

    # 5. Risk & Uncertainty Mitigation
    risk_mitigation = (
        f"Forecast models assume past deliveries reflect true customer demand. If recent promotional spikes, "
        f"unfulfilled customer orders, or supplier delays occur, adjust safety buffer by +15%. "
        f"All purchase orders remain drafts until reviewed and approved by authorized personnel."
    )

    return {
        "provider": "SmartERP Local Copilot (Deterministic Analytical Engine)",
        "model": "rule-based-erp-evaluator-v2",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "headline": headline,
        "demand_analysis": demand_analysis,
        "depletion_timeline": depletion_timeline,
        "procurement_advice": procurement_advice,
        "risk_mitigation": risk_mitigation,
        "key_metrics": {
            "risk_level": level,
            "on_hand": on_hand,
            "recommended_order_qty": suggested_qty if reorder_rec else 0,
            "days_to_stockout": days_to_zero,
            "lead_time_days": lead_time,
        },
    }


async def _call_openai(context: dict) -> dict | None:
    """Query OpenAI API if OPENAI_API_KEY is configured."""
    if not settings.OPENAI_API_KEY:
        return None
    url = "https://api.openai.com/v1/chat/completions"
    headers = {"Authorization": f"Bearer {settings.OPENAI_API_KEY}", "Content-Type": "application/json"}
    system_prompt = (
        "You are an expert AI ERP & Supply Chain Copilot for small-medium businesses. "
        "Analyze the provided quantitative inventory forecast data and return a JSON object with keys: "
        "'headline', 'demand_analysis', 'depletion_timeline', 'procurement_advice', 'risk_mitigation'. "
        "Strictly adhere to the provided numbers. Never hallucinate quantities or dates."
    )
    user_prompt = f"Inventory Context:\n{json.dumps(context, indent=2)}\n\nGenerate professional executive briefing in JSON."

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                url,
                headers=headers,
                json={
                    "model": settings.LLM_MODEL or "gpt-4o-mini",
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.2,
                },
            )
            if resp.status_code == 200:
                data = resp.json()
                content = json.loads(data["choices"][0]["message"]["content"])
                return {
                    "provider": "OpenAI Cloud LLM",
                    "model": settings.LLM_MODEL or "gpt-4o-mini",
                    "generated_at": datetime.now(timezone.utc).isoformat(),
                    "headline": content.get("headline", ""),
                    "demand_analysis": content.get("demand_analysis", ""),
                    "depletion_timeline": content.get("depletion_timeline", ""),
                    "procurement_advice": content.get("procurement_advice", ""),
                    "risk_mitigation": content.get("risk_mitigation", ""),
                    "key_metrics": {
                        "risk_level": context["risk_level"],
                        "on_hand": context["on_hand"],
                        "recommended_order_qty": context["suggested_quantity"],
                        "days_to_stockout": context["days_to_zero"],
                        "lead_time_days": context["lead_time_days"],
                    },
                }
    except Exception as e:
        logger.warning(f"OpenAI call failed, falling back to local copilot: {e}")
    return None


async def _call_ollama(context: dict) -> dict | None:
    """Query a local Ollama instance (e.g. running llama3 or mistral) if reachable."""
    if not settings.OLLAMA_BASE_URL:
        return None
    url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat"
    system_prompt = (
        "You are an expert ERP Supply Chain Copilot. Output only a valid JSON object with keys: "
        "'headline', 'demand_analysis', 'depletion_timeline', 'procurement_advice', 'risk_mitigation'."
    )
    user_prompt = f"Forecast Data:\n{json.dumps(context, indent=2)}\n\nGenerate JSON executive briefing:"

    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.post(
                url,
                json={
                    "model": "llama3",
                    "format": "json",
                    "stream": False,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            if resp.status_code == 200:
                data = resp.json()
                content = json.loads(data["message"]["content"])
                return {
                    "provider": "Ollama Local LLM (Self-Hosted)",
                    "model": "llama3",
                    "generated_at": datetime.now(timezone.utc).isoformat(),
                    "headline": content.get("headline", ""),
                    "demand_analysis": content.get("demand_analysis", ""),
                    "depletion_timeline": content.get("depletion_timeline", ""),
                    "procurement_advice": content.get("procurement_advice", ""),
                    "risk_mitigation": content.get("risk_mitigation", ""),
                    "key_metrics": {
                        "risk_level": context["risk_level"],
                        "on_hand": context["on_hand"],
                        "recommended_order_qty": context["suggested_quantity"],
                        "days_to_stockout": context["days_to_zero"],
                        "lead_time_days": context["lead_time_days"],
                    },
                }
    except Exception:
        pass
    return None


async def generate_stock_briefing_async(forecast_data: dict) -> dict:
    """Generate predictive stock strategy briefing using cloud LLM, Ollama, or local copilot."""
    context = _build_prompt_payload(forecast_data)

    # 1. Try OpenAI if configured
    if settings.OPENAI_API_KEY:
        ai_res = await _call_openai(context)
        if ai_res:
            return ai_res

    # 2. Try Ollama local LLM if configured
    if settings.LLM_PROVIDER in ("ollama", "auto"):
        ollama_res = await _call_ollama(context)
        if ollama_res:
            return ollama_res

    # 3. Instant Built-in Local Copilot Engine (zero external dependencies)
    return _local_expert_briefing(context)


def generate_stock_briefing(forecast_data: dict) -> dict:
    """Synchronous entry point for generating stock strategy briefing."""
    import asyncio
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # If in async loop, use local briefing directly to prevent event loop blocking
            context = _build_prompt_payload(forecast_data)
            return _local_expert_briefing(context)
        return loop.run_until_complete(generate_stock_briefing_async(forecast_data))
    except Exception:
        context = _build_prompt_payload(forecast_data)
        return _local_expert_briefing(context)
