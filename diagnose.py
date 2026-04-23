"""Script de diagnóstico: prueba cada endpoint de FMP /stable con tu key.

Uso:
    python diagnose.py

Muestra qué endpoints están disponibles en tu plan actual.
"""
import requests
from fmp import get_api_key, BASE_URL

KEY = get_api_key()
TICKER = "AAPL"

if not KEY:
    print("ERROR: No hay API key configurada. Edita config.py primero.")
    raise SystemExit(1)

print(f"Usando key: {KEY[:8]}...{KEY[-4:]} (longitud: {len(KEY)})")
print(f"Base URL: {BASE_URL}\n")

# Endpoints /stable — todos usan ?symbol=TICKER
endpoints = [
    ("Quote (precio actual)",         "/quote",                    {"symbol": TICKER}),
    ("Profile (perfil empresa)",      "/profile",                  {"symbol": TICKER}),
    ("Ratios TTM (P/E, P/B...)",      "/ratios-ttm",               {"symbol": TICKER}),
    ("Key Metrics TTM (ROE, ROA)",    "/key-metrics-ttm",          {"symbol": TICKER}),
    ("Income Growth (crecimiento)",   "/income-statement-growth",  {"symbol": TICKER, "limit": 5}),
    ("Historical prices (1 año)",     "/historical-price-eod/light",
        {"symbol": TICKER, "from": "2025-04-20", "to": "2026-04-20"}),
    ("Batch quote (varios tickers)",  "/batch-quote",              {"symbols": "AAPL,MSFT"}),
]

print(f"{'Endpoint':<40} {'HTTP':<8} {'Estado'}")
print("-" * 80)

works = []
blocked = []

for label, path, params in endpoints:
    url = f"{BASE_URL}{path}"
    params_with_key = dict(params)
    params_with_key["apikey"] = KEY
    try:
        r = requests.get(url, params=params_with_key, timeout=10)
        code = r.status_code
        if code == 200:
            try:
                data = r.json()
                has_data = bool(data) and (
                    (isinstance(data, list) and len(data) > 0) or
                    (isinstance(data, dict) and len(data) > 0)
                )
                if isinstance(data, dict) and "Error Message" in data:
                    status = f"ERROR: {data['Error Message'][:50]}"
                    blocked.append(label)
                else:
                    status = "OK (datos recibidos)" if has_data else "OK (sin datos)"
                    if has_data:
                        works.append(label)
                    else:
                        blocked.append(label)
            except Exception:
                status = "OK pero JSON inválido"
                blocked.append(label)
        elif code == 401:
            status = "KEY INVALIDA — revisa config.py"
            blocked.append(label)
        elif code == 403:
            status = "NO EN TU PLAN — requiere pago"
            blocked.append(label)
        elif code == 429:
            status = "LIMITE DIARIO ALCANZADO"
            blocked.append(label)
        else:
            status = f"Error inesperado ({code})"
            blocked.append(label)
        print(f"{label:<40} {code:<8} {status}")
    except Exception as e:
        print(f"{label:<40} {'ERR':<8} {e}")

print("\n" + "=" * 80)
print(f"ENDPOINTS QUE FUNCIONAN: {len(works)}")
for w in works:
    print(f"   OK  {w}")
print(f"\nENDPOINTS BLOQUEADOS: {len(blocked)}")
for b in blocked:
    print(f"   --  {b}")
print("=" * 80)

if len(works) == 0:
    print("\nNinguno funciona — probablemente la API key está mal.")
    print("Verifica en https://site.financialmodelingprep.com/developer/docs")
elif len(blocked) > 0:
    print("\nAlgunos endpoints están bloqueados en tu plan actual.")
    print("La app sigue funcionando con lo que hay disponible; los campos")
    print("que no se pudieron obtener aparecerán como '—' en la interfaz.")
else:
    print("\n¡Todos los endpoints funcionan! La app debería ir perfecta.")
