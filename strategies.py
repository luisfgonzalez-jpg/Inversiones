"""Estrategias de inversión: conjuntos de criterios para evaluar acciones.

Cada estrategia define una serie de criterios. Cada criterio tiene:
    - key: ruta en los datos ("fundamental.pe_ratio", "technical.rsi", etc.)
    - op: operador ("lt", "gt", "between", "in")
    - value: umbral o lista de valores
    - weight: peso relativo (se usa para el score final)
    - label: descripción legible

La función evaluate() devuelve el score (0-100) y el detalle de cada criterio.
"""
from __future__ import annotations
from typing import Any, Dict, List


STRATEGIES: Dict[str, Dict[str, Any]] = {
    "value": {
        "name": "Value Investing (Benjamin Graham / Buffett)",
        "description": "Busca empresas infravaloradas con finanzas sólidas y precio razonable.",
        "criteria": [
            {"key": "fundamental.pe_ratio",       "op": "between", "value": [0, 20],   "weight": 2, "label": "P/E menor a 20"},
            {"key": "fundamental.pb_ratio",       "op": "between", "value": [0, 3],    "weight": 2, "label": "P/B menor a 3"},
            {"key": "fundamental.roe",            "op": "gt",      "value": 12,        "weight": 2, "label": "ROE > 12%"},
            {"key": "fundamental.debt_to_equity", "op": "between", "value": [0, 100],  "weight": 2, "label": "Deuda/Patrimonio < 100"},
            {"key": "fundamental.current_ratio",  "op": "gt",      "value": 1.5,       "weight": 1, "label": "Current Ratio > 1.5"},
            {"key": "fundamental.profit_margin",  "op": "gt",      "value": 8,         "weight": 1, "label": "Margen neto > 8%"},
        ],
    },
    "growth": {
        "name": "Growth Investing",
        "description": "Prioriza crecimiento fuerte de ingresos y beneficios.",
        "criteria": [
            {"key": "growth.revenue_growth",         "op": "gt",   "value": 15,   "weight": 3, "label": "Crecimiento ingresos > 15%"},
            {"key": "growth.earnings_growth",        "op": "gt",   "value": 15,   "weight": 3, "label": "Crecimiento beneficios > 15%"},
            {"key": "growth.earnings_quarterly_growth", "op": "gt","value": 10,   "weight": 2, "label": "Crecimiento trimestral > 10%"},
            {"key": "fundamental.roe",               "op": "gt",   "value": 15,   "weight": 2, "label": "ROE > 15%"},
            {"key": "fundamental.peg_ratio",         "op": "between","value":[0,2],"weight": 2, "label": "PEG < 2"},
            {"key": "fundamental.operating_margin",  "op": "gt",   "value": 15,   "weight": 1, "label": "Margen operativo > 15%"},
        ],
    },
    "dividend": {
        "name": "Dividendos",
        "description": "Empresas con dividendos atractivos y sostenibles.",
        "criteria": [
            {"key": "fundamental.dividend_yield", "op": "between", "value": [2, 8],  "weight": 3, "label": "Dividend yield 2-8%"},
            {"key": "fundamental.payout_ratio",   "op": "between", "value": [0, 70], "weight": 2, "label": "Payout ratio < 70%"},
            {"key": "fundamental.roe",            "op": "gt",      "value": 10,      "weight": 2, "label": "ROE > 10%"},
            {"key": "fundamental.debt_to_equity", "op": "between", "value": [0, 150],"weight": 1, "label": "Deuda/Patrimonio < 150"},
            {"key": "fundamental.profit_margin",  "op": "gt",      "value": 5,       "weight": 1, "label": "Margen neto > 5%"},
        ],
    },
    "quality": {
        "name": "Calidad (Quality)",
        "description": "Empresas con alta rentabilidad sobre capital y baja deuda.",
        "criteria": [
            {"key": "fundamental.roe",            "op": "gt",      "value": 20,      "weight": 3, "label": "ROE > 20%"},
            {"key": "fundamental.roa",            "op": "gt",      "value": 8,       "weight": 2, "label": "ROA > 8%"},
            {"key": "fundamental.profit_margin",  "op": "gt",      "value": 15,      "weight": 2, "label": "Margen neto > 15%"},
            {"key": "fundamental.operating_margin","op": "gt",     "value": 20,      "weight": 2, "label": "Margen operativo > 20%"},
            {"key": "fundamental.debt_to_equity", "op": "between", "value": [0, 80], "weight": 2, "label": "Deuda/Patrimonio < 80"},
            {"key": "fundamental.current_ratio",  "op": "gt",      "value": 1.5,     "weight": 1, "label": "Current Ratio > 1.5"},
        ],
    },
    "technical": {
        "name": "Momentum Técnico",
        "description": "Señales técnicas de tendencia positiva sin sobrecompra extrema.",
        "criteria": [
            {"key": "technical.price_vs_sma50",  "op": "gt",      "value": 0,           "weight": 2, "label": "Precio > SMA 50"},
            {"key": "technical.price_vs_sma200", "op": "gt",      "value": 0,           "weight": 2, "label": "Precio > SMA 200"},
            {"key": "technical.rsi",             "op": "between", "value": [40, 70],    "weight": 2, "label": "RSI entre 40 y 70"},
            {"key": "technical.trend",           "op": "in",      "value": ["alcista", "alcista fuerte"], "weight": 2, "label": "Tendencia alcista"},
            {"key": "technical.pct_from_high",   "op": "gt",      "value": -15,         "weight": 1, "label": "A menos del 15% del máximo"},
        ],
    },
}


def _get_value(data: Dict[str, Any], key: str):
    parts = key.split(".")
    cur = data
    for p in parts:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(p)
    return cur


def _check(op: str, value, threshold) -> bool:
    if value is None:
        return False
    try:
        if op == "gt":
            return float(value) > float(threshold)
        if op == "lt":
            return float(value) < float(threshold)
        if op == "between":
            lo, hi = float(threshold[0]), float(threshold[1])
            return lo <= float(value) <= hi
        if op == "in":
            return value in threshold
    except (TypeError, ValueError):
        return False
    return False


def evaluate(data: Dict[str, Any], strategy_key: str) -> Dict[str, Any]:
    """Evalúa un stock contra una estrategia y devuelve el detalle."""
    strategy = STRATEGIES.get(strategy_key)
    if not strategy:
        return {"error": f"Estrategia desconocida: {strategy_key}"}

    results: List[Dict[str, Any]] = []
    total_weight = 0
    earned_weight = 0

    for c in strategy["criteria"]:
        value = _get_value(data, c["key"])
        passed = _check(c["op"], value, c["value"])
        weight = c.get("weight", 1)
        total_weight += weight
        if passed:
            earned_weight += weight
        results.append({
            "label": c["label"],
            "key": c["key"],
            "value": value,
            "threshold": c["value"],
            "operator": c["op"],
            "passed": passed,
            "weight": weight,
        })

    score = round((earned_weight / total_weight) * 100, 1) if total_weight > 0 else 0
    if score >= 80:
        recommendation = "COMPRAR"
        color = "success"
    elif score >= 60:
        recommendation = "Considerar"
        color = "info"
    elif score >= 40:
        recommendation = "Neutral"
        color = "warning"
    else:
        recommendation = "Evitar"
        color = "danger"

    return {
        "strategy": strategy_key,
        "strategy_name": strategy["name"],
        "strategy_description": strategy["description"],
        "score": score,
        "recommendation": recommendation,
        "color": color,
        "criteria_passed": sum(1 for r in results if r["passed"]),
        "criteria_total": len(results),
        "details": results,
    }


def evaluate_all(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Evalúa todos los estrategias disponibles."""
    return [evaluate(data, key) for key in STRATEGIES.keys()]


def list_strategies() -> List[Dict[str, str]]:
    return [
        {"key": k, "name": v["name"], "description": v["description"]}
        for k, v in STRATEGIES.items()
    ]
