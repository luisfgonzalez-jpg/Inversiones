"""Servidor Flask: portfolio tracker y analizador de acciones."""
from __future__ import annotations

import os
from datetime import datetime
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash

from models import db, Transaction, Watchlist
from analysis import get_stock_info, compute_portfolio
from strategies import evaluate, evaluate_all, list_strategies, STRATEGIES
from fmp import FMPError, MissingAPIKeyError, get_api_key


BASE_DIR = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)
app.config["SECRET_KEY"] = "cambiar-esto-en-produccion"
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{os.path.join(BASE_DIR, 'portfolio.db')}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

with app.app_context():
    db.create_all()


# ---------- Páginas ----------

@app.route("/")
def index():
    transactions = Transaction.query.all()
    portfolio = compute_portfolio(transactions)
    return render_template(
        "index.html",
        portfolio=portfolio,
        strategies=list_strategies(),
    )


@app.route("/transactions", methods=["GET"])
def transactions_page():
    transactions = Transaction.query.order_by(Transaction.date.desc()).all()
    return render_template("transactions.html", transactions=transactions)


@app.route("/analyzer")
def analyzer_page():
    return render_template(
        "analyzer.html",
        strategies=list_strategies(),
        api_key_configured=bool(get_api_key()),
    )


@app.route("/watchlist")
def watchlist_page():
    items = Watchlist.query.order_by(Watchlist.added_on.desc()).all()
    return render_template("watchlist.html", items=items, strategies=list_strategies())


# ---------- API ----------

@app.route("/api/transactions", methods=["POST"])
def api_add_transaction():
    data = request.form or request.json or {}
    try:
        date_str = data.get("date")
        date = datetime.fromisoformat(date_str) if date_str else datetime.utcnow()
        tx = Transaction(
            ticker=data["ticker"].upper().strip(),
            action=data["action"].upper().strip(),
            quantity=float(data["quantity"]),
            price=float(data["price"]),
            fees=float(data.get("fees") or 0),
            date=date,
            notes=data.get("notes", ""),
        )
        db.session.add(tx)
        db.session.commit()
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400

    if request.form:
        flash(f"Transacción registrada: {tx.action} {tx.quantity} {tx.ticker}", "success")
        return redirect(url_for("transactions_page"))
    return jsonify({"ok": True, "transaction": tx.to_dict()})


@app.route("/api/transactions/<int:tx_id>", methods=["DELETE"])
def api_delete_transaction(tx_id):
    tx = Transaction.query.get_or_404(tx_id)
    db.session.delete(tx)
    db.session.commit()
    return jsonify({"ok": True})


@app.route("/api/analyze/<ticker>")
def api_analyze(ticker):
    strategy = request.args.get("strategy", "value")
    try:
        info = get_stock_info(ticker)
    except MissingAPIKeyError as e:
        return jsonify({"ok": False, "error": str(e), "missing_key": True}), 400
    except FMPError as e:
        return jsonify({"ok": False, "error": str(e)}), 404
    except Exception as e:
        return jsonify({"ok": False, "error": f"Error inesperado: {e}"}), 500

    if not info.get("current_price"):
        return jsonify({
            "ok": False,
            "error": f"No hay datos de precio para {ticker}. Verifica el símbolo."
        }), 404

    if strategy == "all":
        evals = evaluate_all(info)
    else:
        evals = [evaluate(info, strategy)]

    return jsonify({"ok": True, "info": info, "evaluations": evals})


@app.route("/api/portfolio")
def api_portfolio():
    transactions = Transaction.query.all()
    return jsonify(compute_portfolio(transactions))


@app.route("/api/portfolio/refresh", methods=["POST"])
def api_portfolio_refresh():
    """Limpia el caché y recalcula el portfolio con precios frescos."""
    import fmp
    fmp.clear_cache()
    transactions = Transaction.query.all()
    return jsonify(compute_portfolio(transactions))


@app.route("/api/portfolio/debug")
def api_portfolio_debug():
    """Diagnóstico: intenta FMP y Yahoo por cada posición y reporta cada fuente."""
    import fmp
    transactions = Transaction.query.all()
    tickers = sorted({tx.ticker.upper() for tx in transactions})
    report = []
    for t in tickers:
        entry = {"ticker": t, "fmp": {}, "yahoo": {}}
        # FMP
        try:
            q = fmp.get_quote(t)
            entry["fmp"] = {"ok": True, "price": q.get("price"),
                             "name": q.get("name")}
        except fmp.NotInPlanError as e:
            entry["fmp"] = {"ok": False, "error": f"NotInPlanError (402/403)"}
        except fmp.FMPError as e:
            entry["fmp"] = {"ok": False, "error": f"FMPError: {e}"}
        except Exception as e:
            entry["fmp"] = {"ok": False, "error": f"{type(e).__name__}: {e}"}

        # Yahoo
        yh = fmp.yahoo_price_detailed(t)
        entry["yahoo"] = {"ok": yh["price"] is not None,
                           "price": yh["price"],
                           "error": yh.get("error")}

        # Stooq
        sq = fmp.stooq_price(t)
        entry["stooq"] = {"ok": sq["price"] is not None,
                           "price": sq["price"],
                           "error": sq.get("error")}

        entry["final_price_used"] = (
            entry["fmp"].get("price")
            or entry["yahoo"].get("price")
            or entry["stooq"].get("price")
        )
        report.append(entry)
    return jsonify({"ok": True, "report": report})


@app.route("/api/watchlist", methods=["POST"])
def api_add_watchlist():
    data = request.form or request.json or {}
    ticker = (data.get("ticker") or "").upper().strip()
    if not ticker:
        return jsonify({"ok": False, "error": "Ticker vacío"}), 400
    existing = Watchlist.query.filter_by(ticker=ticker).first()
    if existing:
        return jsonify({"ok": False, "error": f"{ticker} ya está en la lista"}), 400
    w = Watchlist(ticker=ticker, notes=data.get("notes", ""))
    db.session.add(w)
    db.session.commit()
    if request.form:
        return redirect(url_for("watchlist_page"))
    return jsonify({"ok": True, "item": w.to_dict()})


@app.route("/api/watchlist/<int:item_id>", methods=["DELETE"])
def api_delete_watchlist(item_id):
    w = Watchlist.query.get_or_404(item_id)
    db.session.delete(w)
    db.session.commit()
    return jsonify({"ok": True})


@app.route("/api/screener", methods=["POST"])
def api_screener():
    """Evalúa una lista de tickers contra una estrategia y devuelve ranking."""
    data = request.json or {}
    tickers = data.get("tickers") or []
    strategy = data.get("strategy", "value")
    results = []

    for t in tickers:
        t = t.upper().strip()
        if not t:
            continue
        try:
            info = get_stock_info(t)
            if not info.get("current_price"):
                results.append({"ticker": t, "error": "sin datos"})
                continue
            ev = evaluate(info, strategy)
            results.append({
                "ticker": t,
                "name": info.get("name"),
                "current_price": info.get("current_price"),
                "sector": info.get("sector"),
                "score": ev["score"],
                "recommendation": ev["recommendation"],
                "color": ev["color"],
                "criteria_passed": ev["criteria_passed"],
                "criteria_total": ev["criteria_total"],
            })
        except MissingAPIKeyError as e:
            return jsonify({"ok": False, "error": str(e), "missing_key": True}), 400
        except FMPError as e:
            results.append({"ticker": t, "error": str(e)[:120]})
        except Exception as e:
            results.append({"ticker": t, "error": str(e)[:120]})

    # Ordenar por score descendente (los de error al final)
    results.sort(key=lambda r: (-r.get("score", -1)) if "score" in r else 999)
    return jsonify({"ok": True, "strategy": strategy, "results": results})


@app.route("/api/strategies")
def api_strategies():
    return jsonify({"strategies": list_strategies(), "details": STRATEGIES})


@app.route("/api/cache/clear", methods=["POST"])
def api_clear_cache():
    """Vacía el caché de FMP en memoria."""
    import fmp
    fmp.clear_cache()
    return jsonify({"ok": True, "message": "Caché limpiada"})


@app.route("/api/health")
def api_health():
    """Comprueba que la API key está configurada."""
    return jsonify({
        "ok": True,
        "fmp_key_configured": bool(get_api_key()),
        "data_provider": "Financial Modeling Prep",
    })


if __name__ == "__main__":
    if not get_api_key():
        print("\n" + "=" * 70)
        print("  AVISO: Falta la API key de Financial Modeling Prep.")
        print("  Sin ella no podrás analizar empresas ni ver precios actuales.")
        print("  ")
        print("  1. Regístrate gratis en:")
        print("     https://site.financialmodelingprep.com/developer/docs")
        print("  2. Copia tu API key y pégala en el archivo config.py")
        print("     (o exporta la variable FMP_API_KEY).")
        print("=" * 70 + "\n")
    else:
        print("[OK] API key de FMP detectada.")
    app.run(debug=True, host="127.0.0.1", port=5001)
