"""Offline regressions for multi-turn speech drafts. No private ledger writes."""
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

import app
import smart

FULL = "开了10碗的招牌鱼籽炸酱面,然后买了10碗黄豆酱每个黄豆酱四块五,然后骨盘卖了5碗的山仙豆皮和两碗牛肉面"
PARTIAL = "卖了10碗鱼籽炸酱面，还买了10碗黄豆酱"


class SpeechTests(unittest.TestCase):
    def test_offline(self):
        rows = smart.parse_speech(FULL, None, None)["entries"]
        self.assertEqual([(r["item"],r["unit"],r["amount_cents"]) for r in rows], [
            ("鱼籽炸酱面","碗",18000),("黄豆酱","碗",4500),
            ("三鲜豆皮","份",4500),("牛肉面","碗",4400)])
        self.assertEqual(sum("note" in r for r in rows), 3)
        for item, price in smart.MENU.items():
            sale = smart.parse_speech("卖了两份"+item, None, None)
            self.assertEqual(sale["entries"][0]["amount_cents"], price*200)
            purchase = smart.parse_speech("买了两份"+item, None, None)
            self.assertTrue(purchase["missing_items"])

    def test_replies(self):
        d = smart.parse_speech(PARTIAL, None, None)
        self.assertIn("黄豆酱", d["followup_question"])
        for answer in ("四块五一碗","一共四十五块"):
            result = smart.complete(d, answer, None, None)
            self.assertEqual([r["amount_cents"] for r in result["entries"]], [18000,4500])
            self.assertFalse(result["missing_items"])

    @patch.object(app, "llm_client", None)
    def test_draft_scope_and_save(self):
        c, other = TestClient(app.app), TestClient(app.app)
        for client in (c, other):
            session = client.get("/api/session").json()
            self.assertTrue(session["demo"])
            client.headers["X-Ledger-View"] = session["view"]
        draft = c.post("/api/parse", json={"text":PARTIAL}).json()
        body = dict(text=PARTIAL, token=str(uuid4()), draft_id=draft["draft_id"])
        self.assertEqual(c.post("/api/entries",json=body).status_code,422)
        reply = dict(text="四块五一碗", draft_id=draft["draft_id"])
        self.assertEqual(other.post("/api/parse",json=reply).status_code,409)
        body["draft_id"] = c.post("/api/parse",json=reply).json()["draft_id"]
        for count in (2,0):
            self.assertEqual(c.post("/api/entries",json=body).json()["saved"],count)


if __name__ == "__main__":
    unittest.main()
