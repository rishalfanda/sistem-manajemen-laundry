"""Bilas: operasi satu outlet. Semua waktu berupa milidetik Unix."""
import hashlib
import json
import re
import sqlite3
import time
from contextlib import closing, contextmanager
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATABASE = ROOT / "data" / "bilas.sqlite3"
HOUR = 3_600_000
STAGES = ("Menunggu jemput", "Dijemput", "Di outlet", "Antre cuci", "Dicuci",
          "Dikeringkan", "Dikemas", "Siap", "Diantar", "Selesai", "Dibatalkan")


class Problem(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def now():
    return time.time_ns() // 1_000_000


def initialize(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db:
        if db.execute("PRAGMA user_version").fetchone()[0] not in (0, 1):
            raise RuntimeError("Versi database belum didukung.")
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript((ROOT / "schema.sql").read_text(encoding="utf8"))


@contextmanager
def transaction(path, write=True):
    with closing(sqlite3.connect(path, timeout=8)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db


def require(valid, message="Data pesanan tidak valid.", status=400):
    if not valid:
        raise Problem(message, status)


def text(value, limit=60):
    require(isinstance(value, str) and 0 < len(value.strip()) <= limit and value.isprintable(),
            f"Isi teks wajib diisi, maksimum {limit} karakter.")
    return value.strip()


def integer(value, minimum, maximum):
    require(type(value) is int and minimum <= value <= maximum,
            f"Masukkan bilangan bulat antara {minimum} dan {maximum}.")
    return value


def normalize(phone):
    phone = text(phone, 15)
    require(re.fullmatch(r"[0-9]{9,15}", phone), "Nomor WhatsApp harus 9–15 digit.")
    if phone.startswith("08"):
        phone = "62" + phone[1:]
    require(len(phone) <= 15, "Nomor terlalu panjang.")
    return phone


def check_slot(slot, at):
    require(type(slot) is int and at // 60000 <= slot // 60000 <= (at + 366*24*HOUR) // 60000,
            "Jadwal harus mulai menit ini hingga satu tahun ke depan.")
    return slot


def settings(data):
    return (text(data.get("name")), integer(data.get("tariff"), 1, 10_000_000),
            integer(data.get("fee"), 0, 10_000_000), integer(data.get("hours"), 1, 720))


def config(db):
    return dict(db.execute("SELECT name,tariff,fee,hours,version FROM outlet").fetchone())


def check_version(data, record):
    require(type(data.get("version")) is int and data["version"] == record["version"],
            "Data sudah berubah. Tutup formulir dan periksa data terbaru.", 409)


def update_settings(db, data):
    check_version(data, config(db))
    db.execute("UPDATE outlet SET name=?,tariff=?,fee=?,hours=?,version=version+1", settings(data))


def public_id(key):
    return f"LD-{key:04d}"


QUERY = """
SELECT o.id,o.created,o.version,o.phone,o.name,o.address,o.outlet,o.tariff,o.fee,o.hours,
       o.pick,o.send,o.state,o.slot,o.delivery,o.readyAt,o.finished,o.receiver,o.reason,
       o.notified,o.handled,i.grams,i.total,i.shipping,i.due,i.issued,i.revision,p.paid_at
FROM orders o
LEFT JOIN invoices i ON i.order_id=o.id AND i.revision=(
    SELECT MAX(revision) FROM invoices WHERE order_id=o.id)
LEFT JOIN payments p ON p.order_id=o.id
"""


def serialize(row, at):
    item = dict(row)
    item["id"] = public_id(row["id"])
    item["kg"] = (item.pop("grams") or 0) / 1000
    item["paid"] = row["paid_at"] is not None
    for field in ("pick", "send", "handled", "notified"):
        item[field] = bool(item[field])
    s = row["state"]
    item["urgent"] = 3 <= s <= 6 and row["due"] <= at + 2 * HOUR
    item["reminder"] = bool(s == 7 and not row["handled"] and not row["delivery"]
                            and row["readyAt"] + 24 * HOUR <= at)
    item["follow"] = item["reminder"] or (s in (0, 3, 4, 5, 6, 7, 8) and not row["notified"])
    return item


def dashboard(db):
    at = now()
    return {"settings": config(db), "time": at,
            "orders": [serialize(row, at) for row in db.execute(QUERY + " ORDER BY o.id DESC")]}


def record(db, key):
    row = db.execute(QUERY + " WHERE o.id=?", (key,)).fetchone()
    require(row, "Pesanan tidak ditemukan.", 404)
    return dict(row)


def event(db, key, at, action, state, detail=""):
    db.execute("INSERT INTO events(order_id,at,action,state,detail) VALUES(?,?,?,?,?)",
               (key, at, action, state, detail))


def history(db, key):
    record(db, key)
    return [dict(r) for r in db.execute(
        "SELECT at,action,detail FROM events WHERE order_id=? ORDER BY id DESC", (key,))]


def invoice(db, order, kg, at):
    require(isinstance(kg, str) and re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,2})?", kg),
            "Masukkan berat kg dengan maksimal dua angka desimal.")
    grams = integer(int(Decimal(kg) * 1000), 10, 999000)
    delivery_cost = order["fee"] * (order["pick"] + order["send"])
    total = (grams * order["tariff"] + 500) // 1000 + delivery_cost
    require(total > 0, "Nilai nota harus positif.")
    revision = (order["revision"] or 0) + 1
    due = order["due"] or at + order["hours"] * HOUR
    db.execute("INSERT INTO invoices VALUES(?,?,?,?,?,?,?)",
               (order["id"], revision, at, due, grams, delivery_cost, total))
    return f"Nota v{revision} · {grams} g · Rp{total:,}".replace(",", ".")


def create(db, data):
    at = now()
    req = data.get("requestId")
    require(isinstance(req, str) and re.fullmatch(r"[a-f0-9-]{36}", req), "ID permintaan invalid.")
    fingerprint = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    old = db.execute("SELECT id,fingerprint FROM orders WHERE request_id=?", (req,)).fetchone()
    if old:
        require(old["fingerprint"] == fingerprint, "Formulir ini sudah disimpan.", 409)
        return old["id"]
    cfg = config(db)
    check_version(data, cfg)
    pick, send = data.get("pick"), data.get("send")
    require(type(pick) is bool and type(send) is bool)
    phone = normalize(data.get("phone"))
    name = text(data.get("name"))
    address = text(data.get("address"), 140) if pick or send else ""
    slot = check_slot(data.get("slot"), at) if pick else None
    state = 0 if pick else 3
    db.execute("""INSERT INTO customers VALUES(?,?,?) ON CONFLICT(phone) DO UPDATE SET
                  name=excluded.name,address=coalesce(nullif(excluded.address,''),customers.address)""",
               (phone, name, address))
    key = db.execute("""INSERT INTO orders(request_id,fingerprint,created,phone,name,address,
        outlet,tariff,fee,hours,pick,send,state,slot) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (req, fingerprint, at, phone, name, address, cfg["name"], cfg["tariff"],
         cfg["fee"], cfg["hours"], pick, send, state, slot)).lastrowid
    info = "Menunggu jemput" if pick else invoice(db, record(db, key), data.get("kg"), at)
    event(db, key, at, "Pesanan dibuat", state, info)
    return key


def change(db, key, data):
    order = record(db, key)
    check_version(data, order)
    at = now()
    s = order["state"]
    action = data.get("action")
    info = ""
    if action == "pay":
        require(order["total"] and not order["paid_at"], "Nota belum ada atau sudah lunas.", 409)
        db.execute("INSERT INTO payments VALUES(?,?,?,?)", (key, order["revision"], order["total"], at))
        label = "Pembayaran lunas"
        info = f"Rp{order['total']:,}".replace(",", ".")
    elif action == "correct":
        require(3 <= s <= 7 and not order["paid_at"], "Nota ini sudah dikunci.", 409)
        info = invoice(db, order, data.get("kg"), at) + " · " + text(data.get("reason"), 120)
        order["notified"] = 0
        label = "Koreksi berat"
    elif action == "cancel":
        require(s == 0, "Hanya bisa dibatalkan sebelum dijemput.", 409)
        s = 10
        label = STAGES[s]
    elif action == "reschedule":
        require(s in (0, 8), "Tahap kurir sudah berubah.", 409)
        info = order["reason"] = text(data.get("reason"), 120)
        slot = check_slot(data.get("slot"), at)
        if s == 0:
            order.update(slot=slot, notified=0)
            label = "Jemput ulang"
        else:
            s = 7
            order.update(delivery=slot, notified=1, handled=1)
            label = "Antar ulang"
    elif action == "plan":
        require(s == 7 and order["send"] and not order["delivery"], "Periksa jadwal antar.", 409)
        order.update(delivery=check_slot(data.get("slot"), at), notified=1, handled=1)
        label = "Jadwal antar disepakati"
    elif action == "answered":
        require(s == 7 and not order["delivery"] and not order["handled"])
        order.update(handled=1, notified=1)
        label = "Pelanggan sudah membalas"
    elif action == "contact":
        item = serialize(order, at)
        require(item["follow"] and data.get("reminder") is item["reminder"],
                "Daftar follow-up berubah. Periksa kembali.", 409)
        order["notified"] = 1
        if item["reminder"]:
            order["handled"] = 1
        label = "Pengingat 24 jam dikonfirmasi" if item["reminder"] else "Pelanggan dihubungi"
    elif action == "advance":
        require(s < 9, "Pesanan sudah ditutup.", 409)
        if s == 2:
            info = invoice(db, order, data.get("kg"), at)
            order["notified"] = 0
        elif s == 6:
            order.update(readyAt=at, handled=0, notified=0)
        elif s == 7 and order["send"]:
            require(order["delivery"], "Sepakati jadwal antar dahulu.", 409)
            order["notified"] = 0
        if s == 8 or (s == 7 and not order["send"]):
            info = order["receiver"] = text(data.get("receiver"))
            order["finished"] = at
            s = 9
        else:
            s += 1
        label = STAGES[s]
    else:
        raise Problem("Aksi tidak dikenal.")
    order["state"] = s
    db.execute("""UPDATE orders SET state=:state, slot=:slot, readyAt=:readyAt, delivery=:delivery,
       finished=:finished, receiver=:receiver, reason=:reason, notified=:notified, handled=:handled,
       version=version+1 WHERE id=:id""", order)
    event(db, key, at, label, s, info)
