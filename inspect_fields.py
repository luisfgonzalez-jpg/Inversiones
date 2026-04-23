"""Inspecciona los campos reales que devuelve FMP /stable para AAPL.

Uso:
    python inspect_fields.py

Imprime el JSON completo de cada endpoint para que veamos los nombres exactos.
"""
import json
import requests
from fmp import get_api_key, BASE_URL

KEY = get_api_key()
TICKER = "AAPL"

if not KEY:
    print("ERROR: no hay API key.")
    raise SystemExit(1)


def dump(label, path, params):
    url = f"{BASE_URL}{path}"
    p = dict(params)
    p["apikey"] = KEY
    print("\n" + "=" * 80)
    print(f"  {label}  →  {path}")
    print("=" * 80)
    try:
        r = requests.get(url, params=p, timeout=15)
        if r.status_code != 200:
            print(f"  HTTP {r.status_code}: {r.text[:200]}")
            return
        data = r.json()
        if isinstance(data, list):
            if not data:
                print("  (lista vacía)")
                return
            item = data[0]
            print(f"  (lista con {len(data)} items — mostrando el primero)")
        else:
            item = data
        if isinstance(item, dict):
            for k in sorted(item.keys()):
                v = item[k]
                if isinstance(v, (dict, list)):
                    v = f"<{type(v).__name__}>"
                else:
                    v = str(v)[:60]
                print(f"  {k:<40} = {v}")
        else:
            print(f"  {item!r}")
    except Exception as e:
        print(f"  ERROR: {e}")


dump("QUOTE",            "/quote",                   {"symbol": TICKER})
dump("PROFILE",          "/profile",                 {"symbol": TICKER})
dump("RATIOS TTM",       "/ratios-ttm",              {"symbol": TICKER})
dump("KEY METRICS TTM",  "/key-metrics-ttm",         {"symbol": TICKER})
dump("INCOME GROWTH",    "/income-statement-growth", {"symbol": TICKER, "limit": 3})

print("\n" + "=" * 80)
print("COPIA TODA ESTA SALIDA Y PEGALA EN EL CHAT.")
print("=" * 80)
