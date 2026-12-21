PRAGMA foreign_keys=ON;
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS outlet (
    id INTEGER PRIMARY KEY CHECK (id=1),
    name TEXT NOT NULL, salt BLOB NOT NULL, password_hash BLOB NOT NULL,
    tariff INTEGER NOT NULL CHECK(tariff>0),
    fee INTEGER NOT NULL CHECK(fee>=0),
    hours INTEGER NOT NULL CHECK(hours>0),
    version INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash BLOB PRIMARY KEY, expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS customers (
    phone TEXT PRIMARY KEY, name TEXT NOT NULL, address TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT NOT NULL UNIQUE, fingerprint TEXT NOT NULL,
    created INTEGER NOT NULL, version INTEGER NOT NULL DEFAULT 1,
    phone TEXT NOT NULL REFERENCES customers(phone),
    name TEXT NOT NULL, address TEXT NOT NULL,
    outlet TEXT NOT NULL, tariff INTEGER NOT NULL, fee INTEGER NOT NULL, hours INTEGER NOT NULL,
    pick INTEGER NOT NULL CHECK(pick IN (0,1)), send INTEGER NOT NULL CHECK(send IN (0,1)),
    state INTEGER NOT NULL CHECK(state BETWEEN 0 AND 10),
    slot INTEGER, delivery INTEGER, readyAt INTEGER, finished INTEGER,
    receiver TEXT, reason TEXT,
    notified INTEGER NOT NULL DEFAULT 0, handled INTEGER NOT NULL DEFAULT 0,
    CHECK(state NOT IN (0,1,10) OR pick=1),
    CHECK(state!=8 OR (send=1 AND delivery IS NOT NULL)),
    CHECK(state!=9 OR (finished IS NOT NULL AND receiver IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS invoices (
    order_id INTEGER NOT NULL REFERENCES orders(id),
    revision INTEGER NOT NULL, issued INTEGER NOT NULL, due INTEGER NOT NULL,
    grams INTEGER NOT NULL CHECK(grams BETWEEN 10 AND 999000),
    shipping INTEGER NOT NULL CHECK(shipping>=0), total INTEGER NOT NULL CHECK(total>0),
    PRIMARY KEY(order_id, revision)
);
CREATE TABLE IF NOT EXISTS payments (
    order_id INTEGER PRIMARY KEY, revision INTEGER NOT NULL,
    amount INTEGER NOT NULL CHECK(amount>0), paid_at INTEGER NOT NULL,
    FOREIGN KEY(order_id,revision) REFERENCES invoices(order_id,revision)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id),
    at INTEGER NOT NULL, action TEXT NOT NULL, state INTEGER NOT NULL, detail TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS order_events ON events(order_id,id);
PRAGMA user_version=1;
COMMIT;
