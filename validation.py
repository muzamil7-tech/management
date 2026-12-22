"""Input validation. Each function returns (clean_data, errors)."""
import re

CATEGORIES = ("Breakfast", "Lunch", "Snacks", "Drinks")
PAYMENT_METHODS = ("Student Wallet", "JazzCash", "EasyPaisa")
MAX_QUANTITY = 10


def whole_number(text, low, high):
    """Return text as an int between low and high, or None if it is not valid."""
    text = (text or "").strip()
    if not re.fullmatch(r"[0-9]{1,6}", text):
        return None
    number = int(text)
    return number if low <= number <= high else None


def validate_item(form):
    errors = {}
    name = " ".join(form.get("name", "").split())
    if not 2 <= len(name) <= 40:
        errors["name"] = "Enter a name of 2 to 40 characters."
    category = form.get("category", "")
    if category not in CATEGORIES:
        errors["category"] = "Choose a category."
    price = whole_number(form.get("price"), 1, 5000)
    if price is None:
        errors["price"] = "Enter a whole price from 1 to 5000 PKR."
    stock = whole_number(form.get("stock"), 0, 1000)
    if stock is None:
        errors["stock"] = "Enter a whole number from 0 to 1000."
    item = {"name": name, "category": category, "price": price, "stock": stock,
            "available": 1 if form.get("available") else 0}
    return item, errors


def validate_order(form, slots):
    errors = {}
    student_id = form.get("student_id", "").strip().upper()
    if not re.fullmatch(r"S[0-9]{10}", student_id):
        errors["student_id"] = "Enter your UMT ID, for example S2025065000."
    student_name = " ".join(form.get("student_name", "").split())
    if not 3 <= len(student_name) <= 50:
        errors["student_name"] = "Enter your name (3 to 50 characters)."
    pickup_time = form.get("pickup_time", "")
    if pickup_time not in slots:
        errors["pickup_time"] = "Choose one of the listed pickup times."
    payment_method = form.get("payment_method", "")
    if payment_method not in PAYMENT_METHODS:
        errors["payment_method"] = "Choose a payment method."
    note = " ".join(form.get("note", "").split())
    if len(note) > 100:
        errors["note"] = "Keep the note under 100 characters."

    cart = {}
    for key, value in form.items():
        if not re.fullmatch(r"qty_[0-9]{1,9}", key) or value.strip() in ("", "0"):
            continue
        quantity = whole_number(value, 1, MAX_QUANTITY)
        if quantity is None:
            errors["cart"] = f"Each quantity must be from 1 to {MAX_QUANTITY}."
        else:
            cart[int(key[4:])] = quantity
    if not cart and "cart" not in errors:
        errors["cart"] = "Add at least one item to your order."

    order = {"student_id": student_id, "student_name": student_name, "note": note,
             "pickup_time": pickup_time, "payment_method": payment_method}
    return order, cart, errors
