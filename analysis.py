"""Análisis fundamental, técnico y de crecimiento.

Fuente: Financial Modeling Prep (FMP) — API /stable.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List

import numpy as np

import fmp
from fmp import FMPError, MissingAPIKeyError, NotInPlanError


# ---------- Utilidades ----------

def _safe(value):
    if value is None:
        return None
    try:
        if isinstance(value, float) and math.isnan(value):
            return None
    except Exception:
        pass
    return value


def _pct(value, already_pct: bool = False):
    """Porcentaje 0-100. Si already_pct=True o |v|≥2, asume que ya está 0-100."""
    v = _safe(value)
    if v is None:
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    if already_pct or abs(v) >= 2:
        return round(v, 2)
    return round(v * 100, 2)


def _pct_ratio(value):
    """FMP /stable devuelve ratios (0-1 típicamente). Siempre multiplica por 100.

    Ejemplos:
      0.27 (netProfitMargin) → 27.0
      1.59 (ROE con equity baja)  → 159.0
      0.0019 (dividendYield)   → 0.19
    """
    v = _safe(value)
    if v is None:
        return None
    try:
        return round(float(v) * 100, 2)
    except (TypeError, ValueError):
        return None


def _first(d: dict, *keys):
    """Devuelve el primer valor no-None/no-0 entre los keys dados."""
    for k in keys:
        v = d.get(k)
        if v is not None and v != 0:
            return v
    return None


# ---------- Perfil y precio ----------

def get_stock_info(ticker: str) -> Dict[str, Any]:
    """Devuelve información fundamental, técnica y de crecimiento de un ticker."""
    ticker = ticker.upper().strip()

    cached = fmp.get_cached(ticker)
    if cached:
        return cached

    blocked_endpoints: list = []

    def _safe_call(label, fn, default):
        try:
            return fn()
        except NotInPlanError:
            blocked_endpoints.append(label)
            return default
        except FMPError:
            return default

    # 1. Perfil de la empresa
    profile = _safe_call("profile", lambda: fmp.get_profile(ticker), {})

    # 2. Quote (precio actual)
    quote = _safe_call("quote", lambda: fmp.get_quote(ticker), {})

    # 3. Ratios TTM (P/E, P/B, márgenes, ROE, etc.)
    ratios = _safe_call("ratios-ttm", lambda: fmp.get_ratios_ttm(ticker), {})

    # 4. Key Metrics TTM (enterprise value, dividend yield, ROIC...)
    key_metrics = _safe_call("key-metrics-ttm", lambda: fmp.get_key_metrics_ttm(ticker), {})

    # 5. Crecimiento del income statement
    growth_list = _safe_call("income-growth", lambda: fmp.get_income_growth(ticker), [])

    # 6. Histórico de precios — /stable light
    hist = _safe_call("historical", lambda: fmp.get_historical_prices(ticker, period="1y"), [])

    # Precio actual
    current_price = _safe(quote.get("price")) or _safe(profile.get("price"))
    if current_price in (None, 0) and hist:
        current_price = hist[-1]["close"]

    if not current_price:
        raise FMPError(f"No hay precio para {ticker}. Verifica el símbolo.")

    fundamental = _build_fundamental(ratios, key_metrics, profile, quote)
    technical = _build_technical(hist)
    growth = _build_growth(growth_list, key_metrics)

    result = {
        "ticker": ticker,
        "name": profile.get("companyName") or profile.get("name") or ticker,
        "sector": profile.get("sector"),
        "industry": profile.get("industry"),
        "country": profile.get("country"),
        "currency": profile.get("currency", "USD"),
        "current_price": round(float(current_price), 2),
        "market_cap": _safe(profile.get("mktCap") or profile.get("marketCap")),
        "summary": profile.get("description", "") or (
            (profile.get("companyName", "") + " — " + (profile.get("industry") or "")).strip(" —")
        ),
        "fundamental": fundamental,
        "technical": technical,
        "growth": growth,
        "history": _history_for_chart(hist),
        "blocked_endpoints": blocked_endpoints,
    }

    fmp.set_cached(ticker, result)
    return result


# ---------- Fundamental ----------

def _build_fundamental(ratios: dict, key_metrics: dict, profile: dict, quote: dict) -> Dict[str, Any]:
    """Mapea los campos de FMP /stable al esquema que usan los templates.

    Nombres EXACTOS de /stable (verificados con /ratios-ttm y /key-metrics-ttm):
      - priceToEarningsRatioTTM       (P/E)
      - priceToBookRatioTTM           (P/B)
      - priceToSalesRatioTTM          (P/S)
      - priceToEarningsGrowthRatioTTM (PEG)
      - debtToEquityRatioTTM          (ratio, ej. 1.02 = 102%)
      - currentRatioTTM
      - netProfitMarginTTM, operatingProfitMarginTTM   (ratio 0-1)
      - dividendYieldTTM, dividendPayoutRatioTTM       (ratio 0-1)
      - netIncomePerShareTTM          (EPS TTM)
      - bookValuePerShareTTM
      - returnOnEquityTTM, returnOnAssetsTTM           (ratio 0-1+)
    """
    # Debt/equity: FMP devuelve ratio (1.02). Las estrategias esperan porcentaje (<100).
    debt_to_equity_ratio = _safe(ratios.get("debtToEquityRatioTTM"))
    debt_to_equity_pct = (round(float(debt_to_equity_ratio) * 100, 2)
                          if debt_to_equity_ratio is not None else None)

    return {
        "pe_ratio":         _safe(ratios.get("priceToEarningsRatioTTM")),
        "forward_pe":       None,  # FMP /stable no trae forward P/E en estos endpoints
        "pb_ratio":         _safe(ratios.get("priceToBookRatioTTM")),
        "ps_ratio":         _safe(ratios.get("priceToSalesRatioTTM")),
        "peg_ratio":        _safe(ratios.get("priceToEarningsGrowthRatioTTM")),
        "roe":              _pct_ratio(key_metrics.get("returnOnEquityTTM")
                                        or ratios.get("returnOnEquityTTM")),
        "roa":              _pct_ratio(key_metrics.get("returnOnAssetsTTM")
                                        or ratios.get("returnOnAssetsTTM")),
        "debt_to_equity":   debt_to_equity_pct,
        "current_ratio":    _safe(ratios.get("currentRatioTTM")),
        "profit_margin":    _pct_ratio(ratios.get("netProfitMarginTTM")),
        "operating_margin": _pct_ratio(ratios.get("operatingProfitMarginTTM")),
        "dividend_yield":   _pct_ratio(ratios.get("dividendYieldTTM")),
        "payout_ratio":     _pct_ratio(ratios.get("dividendPayoutRatioTTM")),
        "eps":              _safe(ratios.get("netIncomePerShareTTM")
                                    or key_metrics.get("netIncomePerShareTTM")),
        "book_value":       _safe(ratios.get("bookValuePerShareTTM")
                                    or key_metrics.get("bookValuePerShareTTM")),
    }


# ---------- Técnico ----------

def _build_technical(hist: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not hist:
        return {
            "sma_50": None, "sma_200": None, "rsi": None,
            "price_vs_sma50": None, "price_vs_sma200": None,
            "trend": "sin datos", "volatility": None,
            "high_52w": None, "low_52w": None, "pct_from_high": None,
        }

    closes = np.array([row["close"] for row in hist], dtype=float)
    price = float(closes[-1])

    sma_50 = float(closes[-50:].mean()) if len(closes) >= 50 else None
    sma_200 = float(closes[-200:].mean()) if len(closes) >= 200 else None

    rsi = _rsi(closes, 14)

    if sma_50 and sma_200:
        if price > sma_50 > sma_200:
            trend = "alcista fuerte"
        elif price > sma_50:
            trend = "alcista"
        elif price < sma_50 < sma_200:
            trend = "bajista fuerte"
        elif price < sma_50:
            trend = "bajista"
        else:
            trend = "lateral"
    elif sma_50:
        trend = "alcista" if price > sma_50 else "bajista"
    else:
        trend = "sin datos"

    if len(closes) > 5:
        returns = np.diff(closes) / closes[:-1]
        volatility = float(returns.std() * np.sqrt(252) * 100)
    else:
        volatility = None

    high_52w = float(closes.max())
    low_52w = float(closes.min())
    pct_from_high = ((price - high_52w) / high_52w) * 100 if high_52w else None

    return {
        "sma_50": round(sma_50, 2) if sma_50 else None,
        "sma_200": round(sma_200, 2) if sma_200 else None,
        "rsi": round(rsi, 2) if rsi is not None else None,
        "price_vs_sma50": round(((price - sma_50) / sma_50) * 100, 2) if sma_50 else None,
        "price_vs_sma200": round(((price - sma_200) / sma_200) * 100, 2) if sma_200 else None,
        "trend": trend,
        "volatility": round(volatility, 2) if volatility else None,
        "high_52w": round(high_52w, 2),
        "low_52w": round(low_52w, 2),
        "pct_from_high": round(pct_from_high, 2) if pct_from_high is not None else None,
    }


def _rsi(closes: np.ndarray, period: int = 14):
    if len(closes) < period + 1:
        return None
    deltas = np.diff(closes)
    gains = np.where(deltas > 0, deltas, 0.0)
    losses = np.where(deltas < 0, -deltas, 0.0)
    avg_gain = gains[-period:].mean()
    avg_loss = losses[-period:].mean()
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


# ---------- Crecimiento ----------

def _build_growth(growth_list: List[Dict[str, Any]], key_metrics: dict) -> Dict[str, Any]:
    """FMP /stable /income-statement-growth devuelve lista anual con:
      - growthRevenue       (ratio YoY, ej. 0.064 = 6.4%)
      - growthNetIncome
      - growthEPS, growthEPSDiluted
      - growthOperatingIncome, growthEBITDA, etc.
    """
    revenue_growth = None
    earnings_growth = None
    eps_growth = None
    revenue_cagr = None

    if growth_list and isinstance(growth_list, list):
        # El más reciente primero
        latest = growth_list[0] if growth_list else {}
        revenue_growth = _pct_ratio(latest.get("growthRevenue"))
        earnings_growth = _pct_ratio(
            latest.get("growthNetIncome")
            if latest.get("growthNetIncome") is not None
            else latest.get("growthEPS")
        )
        eps_growth = _pct_ratio(
            latest.get("growthEPSDiluted")
            if latest.get("growthEPSDiluted") is not None
            else latest.get("growthEPS")
        )

        # CAGR de los últimos años usando growthRevenue
        revs = [row.get("growthRevenue") for row in growth_list[:5]
                if row.get("growthRevenue") is not None]
        if len(revs) >= 3:
            try:
                product = 1.0
                for r in revs:
                    product *= (1.0 + float(r))
                cagr = (product ** (1 / len(revs))) - 1
                revenue_cagr = round(cagr * 100, 2)
            except (TypeError, ValueError, ZeroDivisionError):
                revenue_cagr = None

    return {
        "revenue_growth":            revenue_growth,
        "earnings_growth":           earnings_growth,
        "earnings_quarterly_growth": eps_growth,   # usamos growthEPS como proxy
        "revenue_cagr":              revenue_cagr,
    }


# ---------- Histórico para gráfico ----------

def _history_for_chart(hist: List[Dict[str, Any]]) -> Dict[str, list]:
    if not hist:
        return {"dates": [], "prices": []}
    return {
        "dates": [row["date"] for row in hist],
        "prices": [round(float(row["close"]), 2) for row in hist],
    }


# ---------- Portfolio ----------

def compute_portfolio(transactions: list) -> Dict[str, Any]:
    """Calcula posiciones actuales, precios y P&L desde las transacciones."""
    positions: Dict[str, Dict[str, float]] = {}

    for t in transactions:
        pos = positions.setdefault(t.ticker, {
            "ticker": t.ticker, "quantity": 0.0, "cost": 0.0,
            "realized_pnl": 0.0, "buy_qty": 0.0,
        })
        if t.action == "BUY":
            pos["quantity"] += t.quantity
            pos["cost"] += t.quantity * t.price + (t.fees or 0)
            pos["buy_qty"] += t.quantity
        elif t.action == "SELL":
            avg_cost = pos["cost"] / pos["quantity"] if pos["quantity"] > 0 else 0
            pos["quantity"] -= t.quantity
            pos["cost"] -= avg_cost * t.quantity
            pos["realized_pnl"] += (t.price - avg_cost) * t.quantity - (t.fees or 0)

    tickers_with_pos = [t for t, p in positions.items() if p["quantity"] > 0.0001]
    current_prices: Dict[str, float] = {}
    price_errors: Dict[str, str] = {}
    if tickers_with_pos:
        try:
            current_prices = fmp.get_quotes(tickers_with_pos)
        except FMPError as e:
            price_errors["_global"] = str(e)
            current_prices = {}
        # Marcar cuáles no trajeron precio
        for t in tickers_with_pos:
            if t not in current_prices:
                price_errors.setdefault(t, "precio no disponible")

    results = []
    total_value = 0.0
    total_cost = 0.0
    total_realized = 0.0

    for tk, p in positions.items():
        qty = p["quantity"]
        cost = p["cost"]
        realized = p["realized_pnl"]
        total_realized += realized

        if qty <= 0.0001:
            continue

        avg_cost = cost / qty if qty > 0 else 0
        price = current_prices.get(tk)
        market_value = price * qty if price else None
        unrealized = (price - avg_cost) * qty if price else None
        pct = ((price - avg_cost) / avg_cost) * 100 if price and avg_cost > 0 else None

        if market_value is not None:
            total_value += market_value
        total_cost += cost

        results.append({
            "ticker": tk,
            "quantity": round(qty, 4),
            "avg_cost": round(avg_cost, 2),
            "current_price": price,
            "market_value": round(market_value, 2) if market_value else None,
            "cost_basis": round(cost, 2),
            "unrealized_pnl": round(unrealized, 2) if unrealized is not None else None,
            "unrealized_pct": round(pct, 2) if pct is not None else None,
            "realized_pnl": round(realized, 2),
        })

    results.sort(key=lambda x: -(x["market_value"] or 0))

    return {
        "positions": results,
        "total_value": round(total_value, 2),
        "total_cost": round(total_cost, 2),
        "total_unrealized": round(total_value - total_cost, 2) if total_value else 0,
        "total_realized": round(total_realized, 2),
        "total_pnl": round((total_value - total_cost) + total_realized, 2),
        "price_errors": price_errors,
        "fetched_prices": {k: v for k, v in current_prices.items()},
    }
