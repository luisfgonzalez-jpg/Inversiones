"""Cliente para Financial Modeling Prep (FMP) — API /stable.

FMP migró a una nueva base URL /stable. Todas las URLs actuales son de la forma:
    https://financialmodelingprep.com/stable/<endpoint>?symbol=TICKER&apikey=KEY

Plan gratuito: los endpoints de /stable están disponibles.
"""
from __future__ import annotations

import os
import time
import threading
import datetime as dt
from typing import Any, Dict, List, Optional

import requests


BASE_URL = "https://financialmodelingprep.com/stable"
YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart"
TIMEOUT = 15

_YAHOO_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
}

_CACHE: Dict[str, tuple] = {}
_CACHE_TTL = 300  # 5 minutos
_CACHE_LOCK = threading.Lock()


# ---------- Configuración de API key ----------

def get_api_key() -> Optional[str]:
    key = os.environ.get("FMP_API_KEY", "").strip()
    if key:
        return key
    try:
        import config  # type: ignore
        key = getattr(config, "API_KEY", "") or ""
        key = key.strip()
        if key and key != "TU_API_KEY_AQUI":
            return key
    except ImportError:
        pass
    return None


class FMPError(Exception):
    pass


class MissingAPIKeyError(FMPError):
    pass


class NotInPlanError(FMPError):
    """El endpoint existe pero no está en tu plan."""
    pass


# ---------- Cliente HTTP ----------

def _get(path: str, params: Optional[dict] = None, tries: int = 3) -> Any:
    key = get_api_key()
    if not key:
        raise MissingAPIKeyError(
            "Falta la API key de Financial Modeling Prep. "
            "Regístrate gratis en https://site.financialmodelingprep.com/developer/docs "
            "y añade tu key en config.py (API_KEY = '...') o como variable de entorno FMP_API_KEY."
        )

    url = f"{BASE_URL}{path}"
    p = dict(params or {})
    p["apikey"] = key

    last_error: Optional[Exception] = None
    for i in range(tries):
        try:
            r = requests.get(url, params=p, timeout=TIMEOUT)
            if r.status_code == 429:
                time.sleep(2 * (i + 1))
                continue
            if r.status_code == 401:
                raise FMPError(f"API key inválida (401). Verifica config.py.")
            if r.status_code in (402, 403):
                raise NotInPlanError(
                    f"El endpoint {path} no está disponible en tu plan de FMP "
                    f"(HTTP {r.status_code})."
                )
            r.raise_for_status()
            data = r.json()
            if isinstance(data, dict) and "Error Message" in data:
                raise FMPError(data["Error Message"])
            return data
        except NotInPlanError:
            raise
        except requests.RequestException as e:
            last_error = e
            time.sleep(1.5 * (i + 1))

    raise FMPError(f"No se pudo contactar con FMP tras {tries} intentos: {last_error}")


# ---------- Endpoints /stable ----------

def get_profile(ticker: str) -> Dict[str, Any]:
    data = _get("/profile", {"symbol": ticker.upper()})
    if isinstance(data, list) and data:
        return data[0]
    if isinstance(data, dict):
        return data
    return {}


def get_quote(ticker: str) -> Dict[str, Any]:
    data = _get("/quote", {"symbol": ticker.upper()})
    if isinstance(data, list) and data:
        return data[0]
    if isinstance(data, dict):
        return data
    return {}


def get_ratios_ttm(ticker: str) -> Dict[str, Any]:
    data = _get("/ratios-ttm", {"symbol": ticker.upper()})
    if isinstance(data, list) and data:
        return data[0]
    return {}


def get_key_metrics_ttm(ticker: str) -> Dict[str, Any]:
    data = _get("/key-metrics-ttm", {"symbol": ticker.upper()})
    if isinstance(data, list) and data:
        return data[0]
    return {}


def get_income_growth(ticker: str) -> List[Dict[str, Any]]:
    data = _get("/income-statement-growth", {"symbol": ticker.upper(), "limit": 5})
    return data if isinstance(data, list) else []


def get_historical_prices(ticker: str, period: str = "1y") -> List[Dict[str, Any]]:
    """Devuelve lista [{date, close}] en orden cronológico."""
    days = {"1mo": 30, "3mo": 90, "6mo": 180, "1y": 365, "2y": 730, "5y": 1825}.get(period, 365)
    to_date = dt.date.today()
    from_date = to_date - dt.timedelta(days=days)

    data = _get(
        "/historical-price-eod/light",
        {
            "symbol": ticker.upper(),
            "from": from_date.isoformat(),
            "to": to_date.isoformat(),
        },
    )

    # Formato /stable: [{symbol, date, price, volume}]
    if isinstance(data, list):
        series = sorted(data, key=lambda r: r.get("date", ""))
        return [
            {"date": r["date"], "close": float(r.get("price") or r.get("close") or 0)}
            for r in series
            if r.get("date") and (r.get("price") is not None or r.get("close") is not None)
        ]

    # Compatibilidad con el antiguo formato {historical: [...]}
    if isinstance(data, dict) and "historical" in data:
        series = list(reversed(data["historical"]))
        return [
            {"date": r["date"], "close": float(r["close"])}
            for r in series if r.get("close") is not None
        ]
    return []


def yahoo_price(ticker: str) -> Optional[float]:
    """Precio actual desde Yahoo Finance (gratis, sin key, funciona con cualquier ticker)."""
    res = yahoo_price_detailed(ticker)
    return res.get("price")


def yahoo_price_detailed(ticker: str) -> Dict[str, Any]:
    """Como yahoo_price() pero devuelve detalle del error si falla."""
    try:
        r = requests.get(
            f"{YAHOO_CHART}/{ticker.upper()}",
            params={"range": "1d", "interval": "1d"},
            headers=_YAHOO_HEADERS,
            timeout=TIMEOUT,
        )
        if r.status_code != 200:
            return {"price": None, "error": f"HTTP {r.status_code}: {r.text[:120]}"}
        data = r.json()
        meta = data.get("chart", {}).get("result", [{}])[0].get("meta", {})
        price = meta.get("regularMarketPrice") or meta.get("chartPreviousClose")
        if price is None:
            err = data.get("chart", {}).get("error")
            return {"price": None, "error": f"sin precio en respuesta: {err}"}
        return {"price": float(price), "error": None}
    except Exception as e:
        return {"price": None, "error": f"{type(e).__name__}: {str(e)[:120]}"}


def stooq_price(ticker: str) -> Dict[str, Any]:
    """Precio actual desde Stooq (gratis, sin key). CSV simple.

    Stooq usa formato 'aapl.us' para acciones de USA.
    """
    try:
        sym = ticker.lower()
        if "." not in sym:
            sym = f"{sym}.us"
        r = requests.get(
            "https://stooq.com/q/l/",
            params={"s": sym, "f": "sd2t2ohlcv", "h": "", "e": "csv"},
            timeout=TIMEOUT,
        )
        if r.status_code != 200:
            return {"price": None, "error": f"HTTP {r.status_code}"}
        lines = r.text.strip().splitlines()
        if len(lines) < 2:
            return {"price": None, "error": "respuesta vacía"}
        header = [h.strip().lower() for h in lines[0].split(",")]
        row = lines[1].split(",")
        if "close" not in header:
            return {"price": None, "error": f"sin columna close: {lines[0]}"}
        close_idx = header.index("close")
        close = row[close_idx].strip()
        if close.upper() in ("N/D", "N/A", ""):
            return {"price": None, "error": f"Stooq no tiene datos para {ticker}"}
        return {"price": float(close), "error": None}
    except Exception as e:
        return {"price": None, "error": f"{type(e).__name__}: {str(e)[:120]}"}


def get_quotes(tickers: List[str]) -> Dict[str, float]:
    """Precios actuales de varios tickers.

    Estrategia en cascada:
      1. FMP /batch-quote (rápido, pero requiere plan de pago en free)
      2. FMP /quote uno por uno (funciona para tickers grandes en plan free)
      3. Yahoo Finance (gratis, cubre prácticamente cualquier ticker)
    """
    if not tickers:
        return {}

    result: Dict[str, float] = {}

    # Intento 1: batch de FMP
    try:
        symbols = ",".join(t.upper() for t in tickers if t)
        data = _get("/batch-quote", {"symbols": symbols})
        if isinstance(data, list):
            for q in data:
                sym = (q.get("symbol") or "").upper()
                price = q.get("price")
                if sym and price is not None:
                    result[sym] = float(price)
    except FMPError:
        pass  # caemos al siguiente intento

    # Intento 2: FMP individual para los que falten
    missing = [t.upper() for t in tickers if t.upper() not in result]
    for t in missing:
        try:
            q = get_quote(t)
            price = q.get("price")
            if price is not None:
                result[t] = float(price)
        except FMPError:
            continue

    # Intento 3: Yahoo para los que SIGUEN faltando
    still_missing = [t for t in tickers if t.upper() not in result]
    for t in still_missing:
        price = yahoo_price(t)
        if price is not None:
            result[t.upper()] = price

    # Intento 4: Stooq para los que AÚN faltan
    still_missing = [t for t in tickers if t.upper() not in result]
    for t in still_missing:
        res = stooq_price(t)
        if res.get("price") is not None:
            result[t.upper()] = res["price"]

    return result


# ---------- Caché ----------

def get_cached(ticker: str) -> Optional[Dict[str, Any]]:
    with _CACHE_LOCK:
        entry = _CACHE.get(ticker)
        if entry and (time.time() - entry[0]) < _CACHE_TTL:
            return entry[1]
    return None


def set_cached(ticker: str, data: Dict[str, Any]) -> None:
    with _CACHE_LOCK:
        _CACHE[ticker] = (time.time(), data)


def clear_cache() -> None:
    with _CACHE_LOCK:
        _CACHE.clear()
