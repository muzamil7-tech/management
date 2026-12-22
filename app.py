"""Campus Canteen Management System (CCMS) - Flask application.

Run:  python app.py      then open http://127.0.0.1:5000
"""
import secrets
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import segno
from flask import Flask, abort, flash, g, redirect, render_template, request, url_for

import db
from validation import CATEGORIES, PAYMENT_METHODS, validate_item, validate_order

TIME_FORMAT = "%Y-%m-%d %H:%M"
SLOT_MINUTES = 15
ADVANCE_HOURS = 4          # EP2-02: pre-book up to 4 hours ahead
CANCEL_MINUTES = 15        # EP2-03: cancel up to 15 minutes before pickup
OPEN_HOUR, CLOSE_HOUR = 8, 18


def pickup_slots(now, enforce_hours):
    """Pickup times every 15 minutes, from 15 minutes up to 4 hours from now."""
    first = now.replace(second=0, microsecond=0) + timedelta(minutes=SLOT_MINUTES)
    first += timedelta(minutes=-first.minute % SLOT_MINUTES)
    slots = []
    while first <= now + timedelta(hours=ADVANCE_HOURS):
        if not enforce_hours or OPEN_HOUR <= first.hour < CLOSE_HOUR:
            slots.append(first.strftime(TIME_FORMAT))
        first += timedelta(minutes=SLOT_MINUTES)
    return slots


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=secrets.token_hex(16),
        DATABASE=str(Path(__file__).parent / "ccms.db"),
        SLOT_CAPACITY=10,       # orders allowed in one pickup slot
        ENFORCE_HOURS=False,    # True = only 8 AM to 6 PM. False lets us demo at any time.
    )
    app.config.update(config or {})
    db.init_db(app.config["DATABASE"])

    def conn():
        if "db" not in g:
            g.db = db.connect(app.config["DATABASE"])
        return g.db

    @app.teardown_appcontext
    def close_connection(_error):
        if "db" in g:
            g.db.close()

    @app.template_filter("clock")
    def clock(value):
        return datetime.strptime(value, TIME_FORMAT).strftime("%I:%M %p").lstrip("0")

    # ---------- Screen 1: student menu and pre-booking ----------

    def menu_page(form=None, errors=None):
        slots = pickup_slots(datetime.now(), app.config["ENFORCE_HOURS"])
        return render_template(
            "menu.html", items=db.list_items(conn()), categories=CATEGORIES, slots=slots,
            payment_methods=PAYMENT_METHODS, form=form or {}, errors=errors or {})

    @app.get("/")
    def menu():
        return menu_page()

    @app.post("/orders")
    def place_order():
        now = datetime.now()
        slots = pickup_slots(now, app.config["ENFORCE_HOURS"])
        order, cart, errors = validate_order(request.form, slots)
        if errors:
            return menu_page(request.form, errors), 400
        order["created_at"] = now.strftime(TIME_FORMAT)
        try:
            code = db.create_order(conn(), order, cart, app.config["SLOT_CAPACITY"])
        except db.OrderError as error:
            return menu_page(request.form, {"cart": str(error)}), 409
        return redirect(url_for("show_order", code=code))

    @app.get("/orders/<code>")
    def show_order(code):
        order = db.get_order(conn(), code) or abort(404)
        qr = segno.make_qr(order["pickup_code"]).svg_inline(scale=5, dark="#1c2b24")
        return render_template("order.html", order=order, qr=qr,
                               lines=db.order_lines(conn(), order["id"]))

    @app.post("/orders/<code>/cancel")
    def cancel_order(code):
        order = db.get_order(conn(), code) or abort(404)
        pickup = datetime.strptime(order["pickup_time"], TIME_FORMAT)
        try:
            if pickup - datetime.now() < timedelta(minutes=CANCEL_MINUTES):
                raise db.OrderError("Orders can only be cancelled 15 minutes or more before pickup.")
            db.cancel_order(conn(), order["id"])
            flash("Your order was cancelled.", "ok")
        except db.OrderError as error:
            flash(str(error), "error")
        return redirect(url_for("show_order", code=code))

    # ---------- Screen 2: kitchen display and handover ----------

    @app.get("/kitchen")
    def kitchen():
        queue = db.kitchen_queue(conn())
        columns = [(status, [o for o in queue if o["status"] == status]) for status in db.ACTIVE]
        return render_template("kitchen.html", columns=columns)

    @app.post("/kitchen/<int:order_id>/advance")
    def advance(order_id):
        if db.advance_order(conn(), order_id) is None:
            flash("That order was already updated.", "error")
        return redirect(url_for("kitchen"))

    @app.post("/kitchen/claim")
    def claim():
        try:
            order = db.claim_order(conn(), request.form.get("token", "").strip().upper())
            flash(f"Token {order['token']} handed over to {order['student_name']}.", "ok")
        except db.OrderError as error:
            flash(str(error), "error")
        return redirect(url_for("kitchen"))

    # ---------- Screen 3: menu management (CRUD) ----------

    def save_item(item_id=None):
        """Validate the form and insert or update. Returns (item, errors)."""
        item, errors = validate_item(request.form)
        if not errors:
            try:
                if item_id is None:
                    db.add_item(conn(), item)
                else:
                    db.update_item(conn(), item_id, item)
            except sqlite3.IntegrityError:
                errors["name"] = "An item with this name already exists."
        return item, errors

    def admin_page(form=None, errors=None, editing=None):
        return render_template("admin_menu.html", items=db.list_items(conn()),
                               categories=CATEGORIES, editing=editing,
                               form=form or {"available": 1}, errors=errors or {})

    @app.get("/admin/menu")
    def admin_menu():
        return admin_page()

    @app.post("/admin/menu")
    def add_item():
        item, errors = save_item()
        if errors:
            return admin_page(request.form, errors), 400
        flash(f"{item['name']} was added to the menu.", "ok")
        return redirect(url_for("admin_menu"))

    @app.route("/admin/menu/<int:item_id>/edit", methods=["GET", "POST"])
    def edit_item(item_id):
        item = db.get_item(conn(), item_id) or abort(404)
        if request.method == "GET":
            return admin_page(item, editing=item)
        saved, errors = save_item(item_id)
        if errors:
            return admin_page(request.form, errors, editing=item), 400
        flash(f"{saved['name']} was updated.", "ok")
        return redirect(url_for("admin_menu"))

    @app.post("/admin/menu/<int:item_id>/delete")
    def delete_item(item_id):
        item = db.get_item(conn(), item_id) or abort(404)
        db.delete_item(conn(), item_id)
        flash(f"{item['name']} was deleted.", "ok")
        return redirect(url_for("admin_menu"))

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
