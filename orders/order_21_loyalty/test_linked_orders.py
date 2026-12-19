"""Local integration regressions. No calls to a running kitchen or real ledger."""
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

import app


class LinkedOrders(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        fd, filename = tempfile.mkstemp(dir=app.ROOT, suffix=".sqlite3")
        os.close(fd)
        stack.callback(Path(filename).unlink, missing_ok=True)
        stack.enter_context(patch.object(app, "DB_PATH", Path(filename)))
        stack.enter_context(patch.dict(os.environ, {"LOYALTY_SEED": "0", "LOYALTY_OWNER_PIN": ""}))
        stack.enter_context(patch.object(app, "last_quotes", frozenset()))
        self.remote = stack.enter_context(patch.object(app, "kitchen"))
        self.client = stack.enter_context(TestClient(app.app))
        self.member = self.client.post("/api/join", json={"consent_join": True}).json()
        self.path = "/api/members/1/order"
        self.meal = dict(order_type="takeout", request_id="test", items=[
            dict(dish_id=3, name="红烧牛肉面", price_yuan=22, qty=1)])

    def test_offline_and_ownership(self):
        self.remote.side_effect = httpx.ConnectError("offline")
        self.assertEqual(len(self.client.get("/api/menu/linked").json()["items"]), 6)
        self.assertEqual(self.client.post("/api/members/2/order", json=self.meal).status_code, 403)
        fake = dict(self.meal, items=[dict(self.meal["items"][0], price_yuan=99)])
        self.assertEqual(self.client.post(self.path, json=fake).status_code, 409)
        r = self.client.post(self.path, json=self.meal).json()
        self.assertEqual((r["synced_to_17"], r["pickup_code"], r["points_earned"]), (False, None, 17))
        self.assertEqual(self.client.post(self.path, json=self.meal).status_code, 409)
        self.assertFalse(app.sync_order17()["online"])
        self.assertEqual(self.client.get("/api/me").json()["points"], 37)

    def ticket(self, rid, note):
        return dict(id=rid, number=f"{rid:03d}", note=note, created_at=app.now().isoformat(),
                    mode="堂食", total_cents=2200, items=[dict(name="红烧牛肉面", qty=1)])

    def test_parallel_sync(self):
        self.remote.return_value = {"orders": [self.ticket(10, "会员TXJ0001"), self.ticket(9, "散客")]}
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda _: app.sync_order17(), range(4)))
        self.assertEqual(sum(r["synced_count"] for r in results), 2)
        self.assertEqual(self.client.get("/api/me").json()["points"], 42)
        self.assertEqual(app.dashboard()["order17_live"]["linked_revenue"], 44)

    def test_lost_receipt(self):
        self.remote.side_effect = [{"items": [dict(id=3, photo=3, name="红烧牛肉面", cents=2200,
                                                   available=True)]}, httpx.ReadTimeout("lost")]
        self.assertFalse(self.client.post(self.path, json=self.meal).json()["synced_to_17"])
        ticket = self.ticket(7, self.remote.call_args.args[1]["note"])
        ticket["mode"] = "打包"
        self.remote.side_effect = None
        self.remote.return_value = {"orders": [ticket]}
        result = app.sync_order17()
        self.assertEqual((result["pending_count"], result["linked_revenue"]), (0, 17))
        self.assertEqual(self.client.get("/api/me").json()["points"], 37)
        self.assertEqual(app.sync_order17()["synced_count"], 0)


if __name__ == "__main__":
    unittest.main()
