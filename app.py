from flask import Flask, render_template, request, redirect, url_for, flash
from flask_migrate import Migrate
from models import db, Account, Product, History
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = "dev-secret"


app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///app.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)
migrate = Migrate(app, db)


def key_name(name: str) -> str:
    return (name or "").strip().lower()


def to_int(s: str) -> int:
    return int((s or "").strip())


def to_float(s: str) -> float:
    return float((s or "").strip().replace(",", "."))


def get_account() -> Account:
    # w bazie chcemy mieć zawsze 1 konto
    acc = Account.query.get(1)
    if acc is None:
        acc = Account(id=1, balance=1000.0)
        db.session.add(acc)
        db.session.flush()
    return acc


@app.get("/")
def index():
    # zapewnij, że konto istnieje
    with db.session.begin():
        acc = get_account()

    items = Product.query.order_by(Product.name.asc()).all()
    return render_template("index.html", balance=acc.balance, items=items)



@app.post("/zakup")
def zakup():
    name = (request.form.get("name") or "").strip()
    try:
        price = to_float(request.form.get("price"))
        qty = to_int(request.form.get("qty"))
    except:
        flash("Zakup: błędne dane (cena/ilość).", "error")
        return redirect(url_for("index"))

    if name == "":
        flash("Zakup: podaj nazwę produktu.", "error")
        return redirect(url_for("index"))
    if price <= 0 or qty <= 0:
        flash("Zakup: cena i ilość muszą być > 0.", "error")
        return redirect(url_for("index"))

    k = key_name(name)

    try:
        # ATOMOWO: saldo + produkt + historia w jednym zapisie
        with db.session.begin():
            acc = get_account()

            cost = price * qty
            if acc.balance < cost:
                flash(f"Zakup: brak środków. Potrzeba {cost:.2f} PLN.", "error")
                return redirect(url_for("index"))

            # produkt
            p = Product.query.filter_by(key=k).first()
            if p is None:
                p = Product(key=k, name=name, qty=0, last_price=0.0)
                db.session.add(p)

            p.qty = p.qty + qty
            p.last_price = price
            p.name = name  # aktualizuj nazwę wyświetlaną (np. ktoś wpisze poprawną pisownię)

            # saldo
            acc.balance = acc.balance - cost

            msg = f"{name} — {qty} szt. × {price:.2f} = {cost:.2f}. Saldo: {acc.balance:.2f}"
            h = History(
                kind="ZAKUP",
                product_name=name,
                qty=qty,
                unit_price=price,
                delta=-cost,
                balance_after=acc.balance,
                message=msg,
                ts=datetime.utcnow()
            )
            db.session.add(h)

        flash("Zakup zapisany.", "ok")
        return redirect(url_for("index"))
    except Exception:
        db.session.rollback()
        flash("Zakup: błąd zapisu do bazy.", "error")
        return redirect(url_for("index"))


@app.post("/sprzedaz")
def sprzedaz():
    name = (request.form.get("name") or "").strip()
    try:
        qty = to_int(request.form.get("qty"))
    except:
        flash("Sprzedaż: błędna ilość.", "error")
        return redirect(url_for("index"))

    if name == "":
        flash("Sprzedaż: podaj nazwę produktu.", "error")
        return redirect(url_for("index"))
    if qty <= 0:
        flash("Sprzedaż: ilość musi być > 0.", "error")
        return redirect(url_for("index"))

    k = key_name(name)

    try:
        with db.session.begin():
            acc = get_account()

            p = Product.query.filter_by(key=k).first()
            if p is None:
                flash("Sprzedaż: brak takiego produktu w magazynie.", "error")
                return redirect(url_for("index"))

            if p.qty < qty:
                flash(f"Sprzedaż: brak towaru. Dostępne {p.qty} szt.", "error")
                return redirect(url_for("index"))

            if p.last_price <= 0:
                flash("Sprzedaż: brak zapisanej ceny (najpierw zrób zakup z ceną).", "error")
                return redirect(url_for("index"))

            revenue = p.last_price * qty

            # produkt
            p.qty = p.qty - qty
            if p.qty == 0:
                db.session.delete(p)

            # saldo
            acc.balance = acc.balance + revenue

            msg = f"{name} — {qty} szt. × {p.last_price:.2f} = {revenue:.2f}. Saldo: {acc.balance:.2f}"
            h = History(
                kind="SPRZEDAŻ",
                product_name=name,
                qty=qty,
                unit_price=p.last_price,
                delta=revenue,
                balance_after=acc.balance,
                message=msg,
                ts=datetime.utcnow()
            )
            db.session.add(h)

        flash("Sprzedaż zapisana.", "ok")
        return redirect(url_for("index"))
    except Exception:
        db.session.rollback()
        flash("Sprzedaż: błąd zapisu do bazy.", "error")
        return redirect(url_for("index"))


@app.post("/saldo")
def saldo_change():
    try:
        delta = to_float(request.form.get("delta"))
    except:
        flash("Saldo: błędna wartość.", "error")
        return redirect(url_for("index"))

    if delta == 0:
        flash("Saldo: zmiana nie może wynosić 0.", "error")
        return redirect(url_for("index"))

    try:
        with db.session.begin():
            acc = get_account()
            acc.balance = acc.balance + delta

            sign = "+" if delta > 0 else ""
            msg = f"Zmiana salda: {sign}{delta:.2f}. Saldo: {acc.balance:.2f}"
            h = History(
                kind="SALDO",
                product_name=None,
                qty=None,
                unit_price=None,
                delta=delta,
                balance_after=acc.balance,
                message=msg,
                ts=datetime.utcnow()
            )
            db.session.add(h)

        flash("Zmiana salda zapisana.", "ok")
        return redirect(url_for("index"))
    except Exception:
        db.session.rollback()
        flash("Saldo: błąd zapisu do bazy.", "error")
        return redirect(url_for("index"))


@app.get("/historia/")
@app.get("/historia/<int:start>/<int:end>/")
def historia_view(start=None, end=None):
    total = History.query.count()

    # /historia/ => cała historia
    if start is None or end is None:
        rows = History.query.order_by(History.id.asc()).all()
        entries = list(enumerate(rows, start=1))
        return render_template("historia.html", entries=entries, total=total)

    # walidacja zakresu
    if total == 0:
        flash("Historia: brak wpisów. Dostępny zakres: 0.", "error")
        return redirect(url_for("historia_view"))

    if start < 1 or end < 1 or start > end:
        flash(f"Historia: zły zakres. Możliwy zakres: 1–{total}.", "error")
        return redirect(url_for("historia_view"))

    if start > total or end > total:
        flash(f"Historia: zakres nie istnieje. Możliwy zakres: 1–{total}.", "error")
        return redirect(url_for("historia_view"))

    # pobierz całość i wytnij (proste dla początkującego; przy dużych danych robi się to LIMIT/OFFSET)
    rows = History.query.order_by(History.id.asc()).all()
    sliced = rows[start - 1:end]
    entries = list(enumerate(sliced, start=start))
    return render_template("historia.html", entries=entries, total=total)


if __name__ == "__main__":
    app.run(debug=True)
