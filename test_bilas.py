"""Integration tests with a disposable database and an ephemeral HTTP port."""
import http.client
import json
import secrets
import sqlite3
import tempfile
import threading
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import server
import store


class OutletTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.sqlite3"
        self.cookie = ""
        self.start()
        self.addCleanup(self.stop)
        self.config = dict(name="Outlet Uji", tariff=8000, fee=3000, hours=24)
        self.secret = secrets.token_urlsafe(20)
        self.request("/setup", dict(**self.config, password=self.secret))

    def start(self):
        self.srv = server.make_server(self.path, 0)
        self.thread = threading.Thread(target=self.srv.serve_forever, args=(0.05,))
        self.thread.start()

    def stop(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.thread.join()

    def call(self, path, data=None, origin=None):
        with closing(http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=10)) as conn:
            headers = {"Origin": origin or self.srv.url, "Cookie": self.cookie, "Content-Type": "application/json"}
            conn.request("POST" if data is not None else "GET", "/api"+path,
                         json.dumps(data) if data is not None else None, headers)
            res = conn.getresponse()
            if res.getheader("Set-Cookie"):
                self.cookie = res.getheader("Set-Cookie").split(";")[0]
            return res.status, json.loads(res.read())

    def request(self, path, data=None, status=200):
        code, payload = self.call(path, data)
        self.assertEqual(code, status, payload)
        return payload

    def order(self, **changes):
        args = dict(requestId=str(uuid.uuid4()), version=1, name="Uji", phone="08000000000",
                    address="Alamat uji", kg="2.50", pick=False, send=False)
        args.update(changes)
        return args

    def change(self, o, action="advance", status=200, **fields):
        return self.request("/orders/"+o["id"], dict(action=action, version=o["version"], **fields), status)

    def test_access_and_restart(self):
        order = self.request("/orders", self.order())
        self.request("/setup", {}, 409)
        self.request("/logout", {})
        self.request("/orders", status=401)
        self.assertEqual(self.call("/orders", {}, "http://example.org")[0], 403)
        self.stop()
        self.start()
        self.request("/login", {"password": self.secret})
        self.assertEqual(self.request("/orders")["orders"][0]["id"], order["id"])

    def test_pricing_revisions_and_retry(self):
        args = self.order(total=1, paid=True, state=9, tariff=1)
        a = self.request("/orders", args)
        self.assertEqual((a["state"], a["total"], a["paid"]), (3, 20000, False))
        self.assertEqual(a["id"], self.request("/orders", args)["id"])
        self.request("/orders", dict(args, kg="9"), 409)
        self.request("/settings", dict(self.config, version=1, tariff=9000))
        self.request("/orders", self.order(), 409)
        b = self.change(a, "correct", kg="3", reason="Timbang ulang")
        self.assertEqual((b["revision"], b["total"], b["due"]), (2, 24000, a["due"]))
        c = self.request("/orders", self.order(version=2))
        self.assertEqual(c["total"], 22500)
        self.assertEqual(len(self.request("/orders")["orders"]), 2)

    def test_concurrent_payment(self):
        a = self.request("/orders", self.order())
        def pay(_):
            return self.call("/orders/"+a["id"], dict(action="pay", version=1))[0]
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(pay, range(2))), [200, 409])
        paid = self.request("/orders")["orders"][0]
        self.change(paid, "pay", 409)
        self.change(paid, "correct", 409, kg="1", reason="Uji")
        with store.transaction(self.path, False) as db:
            self.assertEqual(tuple(db.execute("SELECT count(*),sum(amount) FROM payments").fetchone()), (1, 20000))

    def test_courier(self):
        slot = store.now()+store.HOUR
        a = self.request("/orders", self.order(pick=True, send=True, slot=slot))
        self.assertIsNone(a["total"])
        self.change(a, "pay", 409)
        a = self.change(a, "reschedule", slot=slot, reason="Hujan")
        a = self.change(a)
        self.change(a, "cancel", 409)
        a = self.change(a)
        a = self.change(a, kg="4")
        self.assertEqual(a["total"], 38000)
        for _ in range(4):
            a = self.change(a)
        self.change(a, status=409)
        a = self.change(a, "plan", slot=slot)
        a = self.change(a)
        a = self.change(a, "reschedule", slot=slot, reason="Jadwal berubah")
        a = self.change(a)
        self.change(a, status=400)
        a = self.change(a, receiver="Penerima")
        self.assertEqual((a["state"],a["follow"]), (9, False))
        self.change(a, status=409)
        self.assertTrue(self.change(a,"pay")["paid"])

    def test_deadline_and_reminder(self):
        a = self.request("/orders", self.order())
        with patch("store.now", return_value=a["due"]-2*store.HOUR-1):
            self.request("/orders", status=401)
            self.request("/login", {"password": self.secret})
            self.assertFalse(self.request("/orders")["orders"][0]["urgent"])
        with patch("store.now", return_value=a["due"]-2*store.HOUR):
            self.assertTrue(self.request("/orders")["orders"][0]["urgent"])
        for _ in range(4):
            a = self.change(a)
        self.assertFalse(a["urgent"])
        a = self.change(a, "contact", reminder=False)
        self.assertFalse(a["follow"])
        # Keep the test session valid while moving the ready timestamp back a day.
        with store.transaction(self.path) as db:
            db.execute("UPDATE orders SET readyAt=readyAt-?", (24*store.HOUR,))
        a = self.request("/orders")["orders"][0]
        self.assertTrue(a["reminder"])
        a = self.change(a, "contact", reminder=True)
        self.assertFalse(a["follow"])
        self.change(a, "contact", 409, reminder=True)

    def test_invalid_data_and_cancel(self):
        for kg in ("0", "NaN", "1.001", "-1", "999.01", True):
            self.request("/orders", self.order(kg=kg), 400)
        self.assertEqual(self.request("/orders")["orders"], [])
        a = self.request("/orders", self.order(pick=True, slot=store.now()+60000))
        cancelled = self.change(a, "cancel")
        self.assertFalse(cancelled["follow"])
        self.change(cancelled, status=409)

    def test_backup(self):
        self.request("/orders", self.order())
        with patch.object(store, "ROOT", self.path.parent), patch.object(store, "DATABASE", self.path):
            server.backup()
        copy = next((self.path.parent/"backups").glob("*.sqlite3"))
        with closing(sqlite3.connect(copy)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM invoices").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
