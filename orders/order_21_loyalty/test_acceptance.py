"""Run from any working directory. Tests only create disposable SQLite files."""
import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import app


class Acceptance(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        fd, filename = tempfile.mkstemp(prefix=".test-", suffix=".sqlite3", dir=app.ROOT)
        os.close(fd)
        self.path = Path(filename)
        self.stack.callback(self.path.unlink, missing_ok=True)
        self.at = datetime(2026, 12, 18, 12, 30, tzinfo=app.CST)
        self.stack.enter_context(patch.object(app, "DB_PATH", self.path))
        self.stack.enter_context(patch.object(app, "now", lambda: self.at))
        self.stack.enter_context(patch.dict(os.environ, {"LOYALTY_OWNER_PIN": "", "LOYALTY_SEED": "1"}))
        self.client = self.stack.enter_context(TestClient(app.app))

    def post(self, url, status=200, **body):
        response = self.client.post("/api/" + url, json=body)
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def get(self, url):
        response = self.client.get("/api/" + url)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def join(self, **fields):
        return self.post("join", name="测试街坊", consent_join=True, **fields)

    def notify(self, mid, status, channel="wechat"):
        return self.post("notify", status, member_id=mid, message="测试到店提醒", channel=channel)

    def sql(self, query, params=()):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute(query, params).fetchall()

    def test_01_seed_and_health(self):
        self.assertEqual(self.get("health")["status"], "ok")
        self.assertIn("陶仙居", self.client.get("/").text)
        for f in ("app.js", "style.css", "bowl.svg", "noodles.png"):
            self.assertEqual(self.client.get("/static/" + f).status_code, 200)
        app.initialize()  # restart must not duplicate demo data
        d = self.get("dashboard")
        self.assertEqual((d["active_members"], len(d["members"]), d["purchases"]), (40, 40, 180))
        self.assertEqual(self.sql("SELECT count(*) FROM points"), [(220,)])
        self.assertTrue(all("identity_hash" not in row for row in d["members"]))
        self.assertEqual(self.sql("SELECT count(*) FROM reminders"), [(0,)])
        self.assertEqual(self.sql("""SELECT count(*) FROM purchases p LEFT JOIN points t ON p.id=t.purchase_id
                                 WHERE t.id IS NULL OR t.delta!=p.paid_cents/100 OR t.member_id!=p.member_id"""), [(0,)])
        self.assertEqual(self.sql("PRAGMA foreign_key_check"), [])
        self.assertEqual(self.sql("PRAGMA integrity_check"), [("ok",)])

    def test_02_opt_in_unsubscribe_exit_rejoin(self):
        self.assertIsNone(self.get("me"))
        self.post("join", 403, consent_join=False, consent_notify=True)
        self.post("join", 422, consent_join=True, consent_notify="true")
        self.post("join", 422, consent_join=True, consent_notify=1)
        self.assertEqual(self.get("dashboard")["active_members"], 40)
        m = self.join()
        mid = m["id"]
        self.assertFalse(m["can_notify"])
        self.assertEqual((m["points"], len(m["points_log"]), len(m["coupons"])), (20, 1, 1))
        self.assertEqual(m["purchases"], [])
        self.post("join", 409, consent_join=True, consent_notify=True)
        self.notify(mid, 403)
        self.post("me/subscribe", 403, consent_notify=False)
        self.notify(mid, 403)
        self.assertEqual(self.get("me")["reminders"], [])
        self.assertTrue(self.post("me/subscribe", consent_notify=True)["can_notify"])
        self.notify(mid, 403, "sms")
        self.assertEqual(self.notify(mid, 200)["delivery"], "local_demo")
        self.assertEqual(len(self.get("me")["reminders"]), 1)
        result = self.post("me/unsubscribe")
        self.assertFalse(result["can_notify"])
        self.assertTrue(result["active"])
        self.assertIsNotNone(result["unsubscribed_at"])
        self.notify(mid, 403)
        self.assertEqual(len(self.get("me")["reminders"]), 1)
        self.post("me/subscribe", consent_notify=True)
        self.assertFalse(self.post("me/exit")["active"])
        self.notify(mid, 403)
        self.post("me/subscribe", 403, consent_notify=True)
        self.post("purchases", 403, member_id=mid, amount_cents=2000)
        self.assertEqual(self.sql("SELECT count(*) FROM reminders WHERE member_id=?", (mid,)), [(1,)])
        again = self.join()
        self.assertEqual((again["id"], again["points"], len(again["coupons"])), (mid, 20, 1))
        self.notify(mid, 403)

    def test_03_red_line_server_and_database(self):
        m = self.join(consent_notify=True)
        self.assertTrue(m["can_notify"])
        self.assertEqual(m["reminders"], [])  # no message is sent automatically
        self.notify(m["id"], 200)
        with TestClient(app.app) as other:
            self.assertIsNone(other.get("/api/me").json())
            self.assertEqual(other.post("/api/me/unsubscribe").status_code, 403)
            self.assertEqual(other.post("/api/me/exit").status_code, 403)
        self.assertEqual(self.client.post("/api/me/exit", headers={"Sec-Fetch-Site":"cross-site"}).status_code, 403)
        self.assertTrue(self.get("me")["can_notify"])
        self.post("me/unsubscribe")
        self.notify(m["id"], 403)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "no active consent"):
            with app.database(write=True) as db:
                db.execute("INSERT INTO reminders(member_id,channel,message,created_at) VALUES(?,'wechat','x',?)",
                           (m["id"], self.at.isoformat()))
        forbidden = [r for r in self.get("dashboard")["members"] if not r["can_notify"]]
        for entry in forbidden:
            self.notify(entry["id"], 403)
        self.assertEqual(self.sql("SELECT count(*) FROM reminders"), [(1,)])
        with patch.dict(os.environ, {"LOYALTY_OWNER_PIN":"test-pin"}):
            self.assertEqual(self.client.get("/api/dashboard").status_code, 401)
            self.assertEqual(self.client.get("/api/dashboard", headers={"X-Owner-Pin":"test-pin"}).status_code, 200)
            self.notify(m["id"], 401)
            self.assertTrue(self.get("me")["active"])

    def test_04_points_coupons_and_atomicity(self):
        m = self.join(birthday_month=12)
        mid = m["id"]
        self.assertEqual(len(m["coupons"]), 2)
        birthday = self.post("me/birthday")
        self.assertEqual(birthday, self.post("me/birthday"))
        self.assertEqual(birthday["expires_on"], "2026-12-31")
        welcome = next(c for c in m["coupons"] if c["kind"] == "welcome")
        for invalid in (0, -1, 12.3, True, "2400"):
            self.post("purchases", 422, member_id=mid, amount_cents=invalid)
        self.post("redeem", 422, member_id=mid, amount_cents=1800)
        self.post("redeem", 404, member_id=1, amount_cents=3000, coupon_id=birthday["id"])
        self.post("redeem", 400, member_id=mid, amount_cents=1499, coupon_id=birthday["id"])
        self.post("redeem", 400, member_id=mid, amount_cents=1999, coupon_id=welcome["id"])
        self.assertEqual(self.get("me")["purchases"], [])
        order = dict(member_id=mid, amount_cents=2880, coupon_id=birthday["id"])
        paid = self.post("redeem", **order)
        self.assertEqual((paid["discount_cents"], paid["paid_cents"], paid["points_earned"]), (800, 2080, 20))
        self.post("redeem", 409, **order)
        self.post("purchases", 409, **order)
        self.assertEqual(self.post("me/birthday")["status"], "used")
        result = self.post("purchases", member_id=mid, amount_cents=2000, coupon_id=welcome["id"])
        self.assertEqual((result["discount_cents"], result["points_earned"]), (500, 15))
        self.post("purchases", member_id=mid, amount_cents=1860, request_id="checkout-1")
        self.post("purchases", 409, member_id=mid, amount_cents=1860, request_id="checkout-1")
        details = self.get(f"members/{mid}")
        self.assertEqual(details["points"], 20 + 20 + 15 + 18)
        self.assertEqual(len(details["points_log"]), 4)
        self.assertEqual(len(details["purchases"]), 3)
        self.assertEqual(len(details["coupons"]), 2)
        self.assertTrue(all(c["status"] == "used" for c in details["coupons"]))
        self.assertEqual({c["purchase_id"] for c in details["coupons"]},
                         {p["id"] for p in details["purchases"] if p["coupon_id"]})
        self.assertEqual(self.get("me")["reminders"], [])
        self.check_metrics()

    def test_05_month_rollover_and_validity(self):
        self.at = datetime(2028, 1, 31, 23, 59, 59, tzinfo=app.CST)
        m = self.join(birthday_month=2)
        self.assertEqual(len(m["coupons"]), 1)
        self.post("me/birthday", 400)
        self.at += timedelta(seconds=1)
        c = next(c for c in self.get("me")["coupons"] if c["kind"]=="birthday")
        self.assertEqual((c["starts_on"], c["expires_on"]), ("2028-02-01", "2028-02-29"))
        self.at = self.at.replace(day=29, hour=23, minute=59, second=59)
        self.post("redeem", member_id=m["id"], amount_cents=2000, coupon_id=m["coupons"][0]["id"])
        self.at += timedelta(seconds=1)
        self.post("redeem", 400, member_id=m["id"], amount_cents=2000, coupon_id=c["id"])
        self.assertEqual(self.get("me")["points"], 35)
        self.at = self.at.replace(year=2029, month=2)
        self.get("dashboard")
        fresh = self.post("me/birthday")
        self.assertNotEqual(fresh["id"], c["id"])
        self.assertEqual(fresh["expires_on"], "2029-02-28")
        self.assertEqual(len(self.get("me")["coupons"]), 3)

    def test_06_simultaneous_coupon_redemption(self):
        m = self.join()
        payload = dict(member_id=m["id"], amount_cents=2288, coupon_id=m["coupons"][0]["id"])
        def submit(_):
            return self.client.post("/api/redeem", json=payload).status_code
        with ThreadPoolExecutor(max_workers=8) as pool:
            statuses = list(pool.map(submit, range(8)))
        self.assertEqual(sorted(statuses), [200] + [409] * 7)
        m = self.get("me")
        self.assertEqual((m["points"], len(m["purchases"]), len(m["points_log"])), (37, 1, 2))

    def check_metrics(self):
        # Independent SQL over base tables, without using app aggregation helpers.
        d = self.get("dashboard")
        day = self.at.date().isoformat()
        end = (self.at.date()+timedelta(days=1)).isoformat()
        start = (self.at.date()-timedelta(days=29)).isoformat()
        for key, low in [("overall", "0001-01-01"), ("last_30", start)]:
            (n, total), = self.sql("""SELECT coalesce(sum(k>=2),0),count(*) FROM (
                SELECT member_id,count(*) k FROM purchases WHERE purchased_at>=? AND purchased_at<?
                GROUP BY member_id)""", (low, end))
            self.assertEqual(d[key], {"numerator":n, "denominator":total, "rate":n/total if total else 0})
        (n, total), = self.sql("""SELECT count(DISTINCT CASE WHEN EXISTS(
            SELECT 1 FROM purchases b WHERE b.member_id=a.member_id AND b.purchased_at<?
            AND (b.purchased_at,b.id)>(a.purchased_at,a.id)) THEN a.member_id END),
            count(DISTINCT a.member_id) FROM purchases a WHERE a.coupon_id IS NOT NULL AND a.purchased_at<?""",
                               (end, end))
        self.assertEqual(d["coupon"], {"numerator":n, "denominator":total, "rate":n/total if total else 0})
        self.assertEqual(len(d["trend"]), 30)
        self.assertEqual([d["trend"][i]["date"] for i in (0,-1)], [start,day])
        dates = self.sql("""WITH ranked AS (SELECT member_id,substr(purchased_at,1,10) AS day,
            row_number() OVER (PARTITION BY member_id ORDER BY purchased_at,id) AS seq FROM purchases)
            SELECT day,count(DISTINCT member_id),count(DISTINCT CASE WHEN seq>=2 THEN member_id END)
            FROM ranked WHERE day BETWEEN ? AND ? GROUP BY day""", (start,day))
        counts = {day:(visitors, returning) for day,visitors,returning in dates}
        for row in d["trend"]:
            self.assertEqual((row["visitors"],row["returning"]), counts.get(row["date"], (0,0)))
        for m in d["members"]:
            self.assertEqual(self.sql("""SELECT count(*),coalesce(sum(purchased_at>=?),0),
                coalesce(sum(paid_cents),0),count(coupon_id) FROM purchases WHERE member_id=? AND purchased_at<?""",
                                      (start, m["id"], end)),
                             [(m["visits"],m["visits_30"],m["paid_cents"],m["redeemed"])])
        return d

    def test_07_exact_rates_and_boundaries(self):
        d = self.check_metrics()
        self.assertEqual([d[k]["rate"] for k in ("overall","last_30","coupon")], [32/40,18/32,21/26])
        self.at += timedelta(days=150)
        self.assertEqual(self.check_metrics()["last_30"]["denominator"],0)
        m = self.join()
        self.assertEqual(self.get("dashboard")["overall"], d["overall"])
        self.post("redeem", member_id=m["id"], amount_cents=2000, coupon_id=m["coupons"][0]["id"])
        self.assertEqual(self.check_metrics()["coupon"]["rate"], 21/27)
        self.at += timedelta(days=29)
        self.post("purchases", member_id=m["id"], amount_cents=2500)
        after = self.check_metrics()
        self.assertEqual(after["last_30"]["rate"], 1)
        self.assertEqual(after["coupon"]["rate"], 22/27)
        self.at += timedelta(days=1)
        self.post("me/exit")
        after = self.check_metrics()
        self.assertEqual(after["last_30"], {"numerator":0,"denominator":1,"rate":0})
        self.assertEqual(after["overall"]["rate"],33/41)
        self.assertEqual(after["active_members"],40)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Acceptance)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        raise SystemExit(1)
    print(f"PASS - all {result.testsRun} acceptance scenarios passed.")

