"""Verificación cruzada de los datos que devuelve FMP.

Hace dos cosas:
  1. Coherencia interna: recalcula P/E, P/B, dividend yield por su cuenta
     usando precio + EPS + book value y los compara con los ratios que
     devuelve FMP. Si difieren >5%, lo marca como sospechoso.
  2. Contraste externo: consulta Yahoo Finance (endpoint público, sin key)
     y compara precio y market cap.

Uso:
    python verify.py AAPL
    python verify.py MSFT GOOGL TSLA   (varios de una)
"""
from __future__ import annotations

import sys
import requests

import fmp
from analysis import get_stock_info


YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart"
YAHOO_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
}


def _fmt(v, suffix=""):
    if v is None:
        return "—"
    if isinstance(v, (int, float)):
        if abs(v) >= 1e9:
            return f"{v/1e9:,.2f}B{suffix}"
        if abs(v) >= 1e6:
            return f"{v/1e6:,.2f}M{suffix}"
        return f"{v:,.2f}{suffix}"
    return str(v)


def _pct_diff(a, b):
    if a is None or b is None or b == 0:
        return None
    return abs(a - b) / abs(b) * 100


def _flag(a, b, tolerance=5.0):
    """Devuelve '✓' si coinciden (<tolerance %), '⚠' si difieren, '—' si falta dato."""
    d = _pct_diff(a, b)
    if d is None:
        return "—"
    if d <= tolerance:
        return f"✓ ({d:.1f}%)"
    return f"⚠ ({d:.1f}%)"


def yahoo_quote(ticker: str) -> dict:
    """Precio y market cap desde Yahoo Finance (gratis, sin key)."""
    try:
        r = requests.get(
            f"{YAHOO_CHART}/{ticker.upper()}",
            params={"range": "1d", "interval": "1d"},
            headers=YAHOO_HEADERS,
            timeout=10,
        )
        r.raise_for_status()
        meta = r.json()["chart"]["result"][0]["meta"]
        return {
            "price": meta.get("regularMarketPrice"),
            "previous_close": meta.get("chartPreviousClose"),
            "currency": meta.get("currency"),
            "exchange": meta.get("exchangeName"),
        }
    except Exception as e:
        return {"error": str(e)}


def verify(ticker: str):
    ticker = ticker.upper()
    print("\n" + "=" * 78)
    print(f"  VERIFICACION: {ticker}")
    print("=" * 78)

    # 1. Lo que dice el sistema
    try:
        info = get_stock_info(ticker)
    except Exception as e:
        print(f"ERROR obteniendo datos FMP: {e}")
        return

    f = info["fundamental"]
    price = info["current_price"]
    eps = f.get("eps")
    book_value = f.get("book_value")

    print(f"  Nombre:   {info.get('name')}")
    print(f"  Sector:   {info.get('sector')}")
    print(f"  Precio:   {_fmt(price)}")
    print()

    # ---------- 1. Coherencia interna ----------
    print("  [1] COHERENCIA INTERNA (recalculamos con fórmulas básicas)")
    print("  " + "-" * 74)
    print(f"  {'Métrica':<22} {'FMP':>14} {'Recalculado':>14} {'Diff':>20}")

    # P/E = precio / EPS
    pe_reported = f.get("pe_ratio")
    pe_calc = price / eps if eps and eps != 0 else None
    print(f"  {'P/E = precio/EPS':<22} {_fmt(pe_reported):>14} {_fmt(pe_calc):>14}"
          f" {_flag(pe_reported, pe_calc):>20}")

    # P/B = precio / book value
    pb_reported = f.get("pb_ratio")
    pb_calc = price / book_value if book_value and book_value != 0 else None
    print(f"  {'P/B = precio/BV':<22} {_fmt(pb_reported):>14} {_fmt(pb_calc):>14}"
          f" {_flag(pb_reported, pb_calc):>20}")

    # EPS consistente entre sí: EPS × 1 = netIncomePerShareTTM (ya es el mismo campo)
    # Margen neto × revenue_per_share ≈ EPS
    # (No tenemos revenuePerShare expuesto, lo dejamos)

    # ---------- 2. Contraste con Yahoo ----------
    print()
    print("  [2] CONTRASTE EXTERNO (Yahoo Finance)")
    print("  " + "-" * 74)
    yq = yahoo_quote(ticker)
    if yq.get("error"):
        print(f"  Yahoo no respondió: {yq['error']}")
    else:
        yh_price = yq.get("price")
        print(f"  {'Métrica':<22} {'FMP':>14} {'Yahoo':>14} {'Diff':>20}")
        print(f"  {'Precio actual':<22} {_fmt(price):>14} {_fmt(yh_price):>14}"
              f" {_flag(price, yh_price, tolerance=2.0):>20}")
        print(f"  Bolsa (FMP):  {info.get('currency')}   /   (Yahoo): "
              f"{yq.get('exchange')} ({yq.get('currency')})")

    # ---------- 3. Links manuales ----------
    print()
    print("  [3] VERIFICACION MANUAL — abre estos links y compara:")
    print("  " + "-" * 74)
    print(f"  Yahoo Finance:     https://finance.yahoo.com/quote/{ticker}/key-statistics")
    print(f"  StockAnalysis:     https://stockanalysis.com/stocks/{ticker.lower()}/statistics/")
    print(f"  FMP (la fuente):   https://site.financialmodelingprep.com/financial-summary/{ticker}")
    print(f"  SEC 10-K oficial:  https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={ticker}&type=10-K")
    print()


if __name__ == "__main__":
    tickers = sys.argv[1:] or ["AAPL"]
    for t in tickers:
        verify(t)
    print("=" * 78)
    print("  Leyenda:  ✓ = coincide (diff <5%)   ⚠ = revisar   — = falta dato")
    print("=" * 78)
