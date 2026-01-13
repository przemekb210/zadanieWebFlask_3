from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()


class Account(db.Model):
    # 1 wiersz z saldem
    id = db.Column(db.Integer, primary_key=True)
    balance = db.Column(db.Float, nullable=False, default=1000.0)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    # klucz normalizowany (do wyszukiwania bez wielkości liter)
    key = db.Column(db.String(200), unique=True, nullable=False)

    # ładna nazwa do wyświetlania
    name = db.Column(db.String(200), nullable=False)

    qty = db.Column(db.Integer, nullable=False, default=0)

    # ostatnia cena zakupu (potrzebna do sprzedaży bez pola "cena")
    last_price = db.Column(db.Float, nullable=False, default=0.0)


class History(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ts = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    # ZAKUP / SPRZEDAŻ / SALDO
    kind = db.Column(db.String(20), nullable=False)

    # dane pomocnicze do kontroli/spójności i wyświetlania
    product_name = db.Column(db.String(200), nullable=True)
    qty = db.Column(db.Integer, nullable=True)
    unit_price = db.Column(db.Float, nullable=True)

    # zmiana salda (dla SALDO: delta; dla zakupu: -cost; dla sprzedaży: +revenue)
    delta = db.Column(db.Float, nullable=False, default=0.0)

    # saldo po operacji (łatwo sprawdzić spójność)
    balance_after = db.Column(db.Float, nullable=False)

    message = db.Column(db.String(500), nullable=False)
