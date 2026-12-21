"""Server lokal Bilas. Jalankan python server.py --open."""
import argparse
import hashlib
import http.client
import json
import re
import secrets
import socket
import sqlite3
import sys
import time
import webbrowser
from collections import deque
from contextlib import closing
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import store
from store import Problem, require


def password_hash(password, salt):
    require(isinstance(password, str) and 10 <= len(password) <= 128 and password.strip(),
            "Gunakan kata sandi 10–128 karakter.")
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000)


def digest(token):
    return hashlib.sha256(token.encode()).digest()


def session(db, token):
    return bool(db.execute("SELECT 1 FROM sessions WHERE token_hash=? AND expires>?",
                           (digest(token), store.now())).fetchone())


def authenticate(db, path, data, failures):
    account = db.execute("SELECT * FROM outlet").fetchone()
    if path == "/api/setup":
        require(not account, "Akun sudah dibuat. Muat ulang untuk masuk.", 409)
        salt = secrets.token_bytes(16)
        values = store.settings(data)
        hashed = password_hash(data.get("password"), salt)
        db.execute("INSERT INTO outlet VALUES(1,?,?,?,?,?,?,1)",
                   (values[0], salt, hashed, *values[1:]))
    else:
        require(account, "Buat akun pemilik dahulu.", 409)
        t = time.monotonic()
        while failures and failures[0] < t - 60:
            failures.popleft()
        require(len(failures) < 6, "Tunggu satu menit sebelum mencoba lagi.", 429)
        hashed = password_hash(data.get("password"), account["salt"])
        if not secrets.compare_digest(account["password_hash"], hashed):
            failures.append(t)
            raise Problem("Kata sandi salah.", 401)
        failures.clear()
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires<=?", (store.now(),))
    db.execute("INSERT INTO sessions VALUES(?,?)", (digest(token), store.now()+12*store.HOUR))
    return token


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, *args):
        pass

    def reply(self, payload, status=200, mime="application/json; charset=utf-8"):
        if not isinstance(payload, bytes):
            payload = json.dumps(payload, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'")
        if self.new_token is not None and status == 200:
            age = 43200 if self.new_token else 0
            self.send_header("Set-Cookie", f"bilas={self.new_token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={age}")
        self.end_headers()
        self.wfile.write(payload)

    def body(self):
        require(self.headers.get("Origin") == self.server.url, "Asal permintaan tidak sesuai.", 403)
        require(self.headers.get_content_type() == "application/json", "Gunakan JSON.", 415)
        length = int(self.headers.get("Content-Length", 0))
        require(0 < length <= 16384, "Ukuran data tidak sesuai.", 413)
        obj = json.loads(self.rfile.read(length).decode())
        require(isinstance(obj, dict))
        return obj

    def api(self, db, path, data):
        cookies = SimpleCookie(self.headers.get("Cookie", ""))
        token = cookies["bilas"].value if "bilas" in cookies else ""
        if data is None and path == "/api/session":
            return {"setup": not db.execute("SELECT 1 FROM outlet").fetchone(),
                    "loggedIn": session(db, token)}
        if data is not None and path in ("/api/setup", "/api/login"):
            self.new_token = authenticate(db, path, data, self.server.failures)
            return {"ok": True}
        if data is not None and path == "/api/logout":
            db.execute("DELETE FROM sessions WHERE token_hash=?", (digest(token),))
            self.new_token = ""
            return {"ok": True}
        require(session(db, token), "Masuk kembali untuk melanjutkan.", 401)
        if data is None:
            if path == "/api/orders":
                return store.dashboard(db)
            match = re.fullmatch(r"/api/orders/LD-([0-9]{1,16})/history", path)
            if match:
                return store.history(db, int(match[1]))
        elif path == "/api/settings":
            store.update_settings(db, data)
            return store.config(db)
        elif path == "/api/customer":
            result = db.execute("SELECT name,address FROM customers WHERE phone=?",
                                (store.normalize(data.get("phone")),)).fetchone()
            return dict(result) if result else {}
        elif path == "/api/orders":
            key = store.create(db, data)
            return store.serialize(store.record(db, key), store.now())
        else:
            match = re.fullmatch(r"/api/orders/LD-([0-9]{1,16})", path)
            if match:
                key = int(match[1])
                store.change(db, key, data)
                return store.serialize(store.record(db, key), store.now())
        raise Problem("Tidak ditemukan.", 404)

    def handle_request(self):
        self.new_token = None
        try:
            require(self.headers.get("Host") == self.server.url[7:], "Gunakan alamat lokal Bilas.", 403)
            path = urlsplit(self.path).path
            if path == "/":
                path = "/index.html"
            if self.command == "GET" and path in ("/index.html", "/skema-laundry.html", "/app.js"):
                mime = "text/javascript" if path.endswith(".js") else "text/html"
                self.reply((store.ROOT / path[1:]).read_bytes(), mime=mime+"; charset=utf-8")
                return
            require(path.startswith("/api/"), "Tidak ditemukan.", 404)
            data = self.body() if self.command == "POST" else None
            with store.transaction(self.server.db_path, data is not None) as db:
                payload = self.api(db, path, data)
            self.reply(payload)
        except Problem as exc:
            self.reply({"error": str(exc)}, exc.status)
        except (ValueError, CookieError, RecursionError):
            self.reply({"error": "Data tidak valid."}, 400)
        except (TimeoutError, ConnectionError):
            return
        except Exception as exc:
            print("Kesalahan internal:", type(exc).__name__, file=sys.stderr)
            self.reply({"error": "Periksa koneksi dan database sebelum mencoba kembali."}, 500)

    do_GET = do_POST = handle_request


PORT = 18745
URL = f"http://127.0.0.1:{PORT}"


class LocalServer(ThreadingHTTPServer):
    allow_reuse_address = False

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def make_server(path=store.DATABASE, port=PORT):
    store.initialize(path)
    server = LocalServer(("127.0.0.1", port), Handler)
    server.db_path = path
    server.url = f"http://127.0.0.1:{server.server_port}"
    server.failures = deque()
    return server


def already_running():
    try:
        with closing(http.client.HTTPConnection("127.0.0.1", PORT, timeout=2)) as conn:
            conn.request("GET", "/api/session")
            response = conn.getresponse()
            return response.status == 200 and set(json.loads(response.read(1024))) == {"setup", "loggedIn"}
    except (OSError, http.client.HTTPException, ValueError, TypeError):
        return False


def backup():
    require(store.DATABASE.is_file(), "Database belum dibuat.")
    target = store.ROOT / "backups" / f"bilas-{store.now()}.sqlite3"
    target.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(store.DATABASE)) as source, closing(sqlite3.connect(target)) as out:
        source.backup(out)
        require(out.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "Cadangan gagal diverifikasi.")
    print(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--backup", action="store_true")
    args = parser.parse_args()
    if args.backup:
        backup()
    elif args.open and already_running():
        webbrowser.open(URL)
    else:
        with make_server() as server:
            print("Bilas aktif di", server.url, "· Ctrl+C untuk berhenti.", flush=True)
            if args.open:
                webbrowser.open(server.url)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
