"""Database access for CCMS. All SQL lives in this file."""
import secrets
import sqlite3
from pathlib import Path

BASE = Path(__file__).parent
ACTIVE = ("Pending", "Preparing", "Ready")
NEXT_STATUS = {"Pending": "Preparing", "Preparing": "Ready"}


class OrderError(Exception):
    """Raised when an order breaks a business rule. The message is shown to the user."""


def connect(path):
    conn = sqlite3.connect(path, isolation_level=None)  # transactions are opened explicitly
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path):
    conn = connect(path)
    conn.executescript((BASE / "schema.sql").read_text(encoding="utf-8"))
    if conn.execute("SELECT COUNT(*) FROM menu_items").fetchone()[0] == 0:
        conn.executescript((BASE / "seed.sql").read_text(encoding="utf-8"))
    conn.close()


# ---------- Menu items ----------

def list_items(conn):
    return conn.execute(
        """SELECT * FROM menu_items
           ORDER BY CASE category WHEN 'Breakfast' THEN 1 WHEN 'Lunch' THEN 2
                                  WHEN 'Snacks' THEN 3 ELSE 4 END, name"""
    ).fetchall()


def get_item(conn, item_id):
    return conn.execute("SELECT * FROM menu_items WHERE id = ?", (item_id,)).fetchone()


def add_item(conn, item):
    conn.execute(
        """INSERT INTO menu_items (name, category, price, stock, available)
           VALUES (:name, :category, :price, :stock, :available)""", item)


def update_item(conn, item_id, item):
    conn.execute(
        """UPDATE menu_items
           SET name = :name, category = :category, price = :price,
               stock = :stock, available = :available
           WHERE id = :id""", {**item, "id": item_id})


def delete_item(conn, item_id):
    conn.execute("DELETE FROM menu_items WHERE id = ?", (item_id,))


# ---------- Orders ----------

def new_token(conn):
    """Return a 4-digit token that no active order is using."""
    used = {r["token"] for r in conn.execute(
        "SELECT token FROM orders WHERE status IN (?, ?, ?)", ACTIVE)}
    while True:
        token = str(secrets.randbelow(9000) + 1000)
        if token not in used:
            return token


def create_order(conn, order, cart, slot_capacity):
    """Save an order and reduce stock. Either everything is saved or nothing is."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        booked = conn.execute(
            "SELECT COUNT(*) FROM orders WHERE pickup_time = ? AND status != 'Cancelled'",
            (order["pickup_time"],)).fetchone()[0]
        if booked >= slot_capacity:
            raise OrderError("This pickup slot is full. Please choose another time.")

        lines, total = [], 0
        for item_id, quantity in cart.items():
            item = get_item(conn, item_id)
            if item is None or not item["available"]:
                raise OrderError("An item in your order is no longer on the menu.")
            if item["stock"] < quantity:
                raise OrderError(f"Only {item['stock']} left of {item['name']}.")
            conn.execute("UPDATE menu_items SET stock = stock - ? WHERE id = ?",
                         (quantity, item_id))
            lines.append((item_id, item["name"], item["price"], quantity))
            total += item["price"] * quantity

        code = secrets.token_hex(6).upper()
        order_id = conn.execute(
            """INSERT INTO orders (token, pickup_code, student_id, student_name, pickup_time,
                                   payment_method, note, total, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (new_token(conn), code, order["student_id"], order["student_name"],
             order["pickup_time"], order["payment_method"], order["note"], total,
             order["created_at"])).lastrowid
        conn.executemany(
            """INSERT INTO order_items (order_id, menu_item_id, item_name, unit_price, quantity)
               VALUES (?, ?, ?, ?, ?)""", [(order_id, *line) for line in lines])
        conn.execute("COMMIT")
        return code
    except Exception:
        conn.execute("ROLLBACK")
        raise


def get_order(conn, code):
    return conn.execute("SELECT * FROM orders WHERE pickup_code = ?", (code,)).fetchone()


def order_lines(conn, order_id):
    return conn.execute("SELECT * FROM order_items WHERE order_id = ? ORDER BY id",
                        (order_id,)).fetchall()


def kitchen_queue(conn):
    """Active orders, earliest pickup time first (EP3-01)."""
    orders = conn.execute(
        """SELECT * FROM orders WHERE status IN (?, ?, ?)
           ORDER BY pickup_time, id""", ACTIVE).fetchall()
    return [{**dict(o), "lines": order_lines(conn, o["id"])} for o in orders]


def advance_order(conn, order_id):
    """Move an order Pending -> Preparing -> Ready. Returns the new status or None."""
    row = conn.execute("SELECT status FROM orders WHERE id = ?", (order_id,)).fetchone()
    new_status = NEXT_STATUS.get(row["status"]) if row else None
    if new_status is None:
        return None
    changed = conn.execute("UPDATE orders SET status = ? WHERE id = ? AND status = ?",
                           (new_status, order_id, row["status"])).rowcount
    return new_status if changed else None


def claim_order(conn, text):
    """Hand over a Ready order by its token or QR code. A second attempt is rejected (EP4-02)."""
    row = conn.execute(
        """SELECT * FROM orders WHERE pickup_code = ? OR token = ?
           ORDER BY status IN ('Pending', 'Preparing', 'Ready') DESC, id DESC LIMIT 1""",
        (text, text)).fetchone()
    if row is None:
        raise OrderError("No order found for this token.")
    if row["status"] == "Claimed":
        raise OrderError(f"Token {row['token']} has already been collected.")
    if row["status"] != "Ready":
        raise OrderError(f"Token {row['token']} is {row['status']}, so it cannot be handed over.")
    conn.execute("UPDATE orders SET status = 'Claimed' WHERE id = ? AND status = 'Ready'",
                 (row["id"],))
    return row


def cancel_order(conn, order_id):
    """Cancel an order the kitchen has not started, and put its stock back (EP2-03)."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        changed = conn.execute(
            "UPDATE orders SET status = 'Cancelled' WHERE id = ? AND status = 'Pending'",
            (order_id,)).rowcount
        if not changed:
            raise OrderError("The kitchen has already started this order.")
        for line in order_lines(conn, order_id):
            conn.execute("UPDATE menu_items SET stock = stock + ? WHERE id = ?",
                         (line["quantity"], line["menu_item_id"]))
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
