PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL,
    phone         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('farmer', 'admin'))
);

CREATE TABLE IF NOT EXISTS centres (
    id       INTEGER PRIMARY KEY,
    name     TEXT NOT NULL,
    location TEXT NOT NULL,
    admin_id INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS slots (
    id        INTEGER PRIMARY KEY,
    centre_id INTEGER NOT NULL REFERENCES centres(id),
    date      TEXT NOT NULL,          -- YYYY-MM-DD
    start     TEXT NOT NULL,          -- HH:MM
    end       TEXT NOT NULL,          -- HH:MM
    capacity  INTEGER NOT NULL CHECK (capacity > 0),
    UNIQUE (centre_id, date, start)
);

CREATE TABLE IF NOT EXISTS bookings (
    id            INTEGER PRIMARY KEY,
    farmer_id     INTEGER NOT NULL REFERENCES users(id),
    slot_id       INTEGER NOT NULL REFERENCES slots(id),
    token         TEXT NOT NULL UNIQUE,
    status        TEXT NOT NULL,
    checked_in_at TEXT,
    created_at    TEXT NOT NULL,
    UNIQUE (farmer_id, slot_id)
);

CREATE TABLE IF NOT EXISTS procurement_records (
    id           INTEGER PRIMARY KEY,
    booking_id   INTEGER NOT NULL UNIQUE REFERENCES bookings(id),
    crop         TEXT NOT NULL,
    unit         TEXT NOT NULL DEFAULT 'kg',
    declared_qty REAL NOT NULL CHECK (declared_qty > 0),
    measured_qty REAL CHECK (measured_qty IS NULL OR measured_qty > 0)
);

CREATE TABLE IF NOT EXISTS status_history (
    id         INTEGER PRIMARY KEY,
    booking_id INTEGER NOT NULL REFERENCES bookings(id),
    old_status TEXT,
    new_status TEXT NOT NULL,
    changed_by INTEGER NOT NULL REFERENCES users(id),
    changed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS payment_records (
    id         INTEGER PRIMARY KEY,
    booking_id INTEGER NOT NULL UNIQUE REFERENCES bookings(id),
    status     TEXT NOT NULL DEFAULT 'Pending'
               CHECK (status IN ('Pending', 'Processing', 'Completed')),
    updated_by INTEGER REFERENCES users(id),
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id         INTEGER PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    message    TEXT NOT NULL,
    is_read    INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_bookings_slot   ON bookings(slot_id, status);
CREATE INDEX IF NOT EXISTS idx_bookings_farmer ON bookings(farmer_id);
CREATE INDEX IF NOT EXISTS idx_history_booking ON status_history(booking_id);
