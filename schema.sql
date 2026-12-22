-- CCMS database schema (SQLite)

CREATE TABLE IF NOT EXISTS menu_items (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL COLLATE NOCASE UNIQUE,
    category   TEXT    NOT NULL CHECK (category IN ('Breakfast', 'Lunch', 'Snacks', 'Drinks')),
    price      INTEGER NOT NULL CHECK (price > 0),          -- PKR
    stock      INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    available  INTEGER NOT NULL DEFAULT 1 CHECK (available IN (0, 1))
);

CREATE TABLE IF NOT EXISTS orders (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    token          TEXT    NOT NULL,                        -- 4 digits, read out at the counter
    pickup_code    TEXT    NOT NULL UNIQUE,                 -- random code stored in the QR
    student_id     TEXT    NOT NULL,
    student_name   TEXT    NOT NULL,
    pickup_time    TEXT    NOT NULL,                        -- YYYY-MM-DD HH:MM
    payment_method TEXT    NOT NULL CHECK (payment_method IN ('Student Wallet', 'JazzCash', 'EasyPaisa')),
    note           TEXT    NOT NULL DEFAULT '',
    total          INTEGER NOT NULL CHECK (total > 0),
    status         TEXT    NOT NULL DEFAULT 'Pending'
                   CHECK (status IN ('Pending', 'Preparing', 'Ready', 'Claimed', 'Cancelled')),
    created_at     TEXT    NOT NULL
);

-- Name and price are copied here so that old orders stay correct
-- after the administrator edits or deletes a menu item.
CREATE TABLE IF NOT EXISTS order_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id     INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    menu_item_id INTEGER REFERENCES menu_items(id) ON DELETE SET NULL,
    item_name    TEXT    NOT NULL,
    unit_price   INTEGER NOT NULL,
    quantity     INTEGER NOT NULL CHECK (quantity > 0)
);

CREATE INDEX IF NOT EXISTS idx_orders_queue ON orders (status, pickup_time);
