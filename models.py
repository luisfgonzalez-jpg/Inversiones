"""Modelos de base de datos SQLite para el portfolio tracker."""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Transaction(db.Model):
    """Registra cada compra o venta de una acción."""
    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)
    ticker = db.Column(db.String(20), nullable=False, index=True)
    action = db.Column(db.String(10), nullable=False)  # BUY / SELL
    quantity = db.Column(db.Float, nullable=False)
    price = db.Column(db.Float, nullable=False)
    fees = db.Column(db.Float, default=0.0)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    notes = db.Column(db.Text, default="")

    def to_dict(self):
        return {
            "id": self.id,
            "ticker": self.ticker,
            "action": self.action,
            "quantity": self.quantity,
            "price": self.price,
            "fees": self.fees,
            "date": self.date.isoformat() if self.date else None,
            "total": self.quantity * self.price + (self.fees or 0),
            "notes": self.notes or "",
        }


class Watchlist(db.Model):
    """Empresas bajo observación para analizar."""
    __tablename__ = "watchlist"

    id = db.Column(db.Integer, primary_key=True)
    ticker = db.Column(db.String(20), nullable=False, unique=True)
    added_on = db.Column(db.DateTime, default=datetime.utcnow)
    notes = db.Column(db.Text, default="")

    def to_dict(self):
        return {
            "id": self.id,
            "ticker": self.ticker,
            "added_on": self.added_on.isoformat() if self.added_on else None,
            "notes": self.notes or "",
        }
