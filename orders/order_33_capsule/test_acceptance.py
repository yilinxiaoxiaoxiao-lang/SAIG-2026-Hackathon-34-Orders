"""Automated acceptance tests for Order #33: Mark 印时间胶囊."""

from __future__ import annotations

import io
import shutil
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

import app as capsule_app

client = TestClient(capsule_app.app)


def _count_capsules(capsule_id: str | None = None) -> int:
    with sqlite3.connect(capsule_app.DB_PATH) as conn:
        if capsule_id:
            row = conn.execute(
                "SELECT COUNT(*) FROM capsules WHERE capsule_id = ?", (capsule_id,)
            ).fetchone()
        else:
            row = conn.execute("SELECT COUNT(*) FROM capsules").fetchone()
    return int(row[0])


def run_acceptance() -> None:
    created_capsule_id: str | None = None
    try:
        # 1. Health check & static entry
        r_health = client.get("/api/health")
        assert r_health.status_code == 200, r_health.text
        assert r_health.json()["status"] == "ok"
        assert r_health.json()["port"] == 8033

        r_home = client.get("/")
        assert r_home.status_code == 200
        assert "Mark 印时间胶囊" in r_home.text
        print("[PASS] 1. Health check & homepage rendered")

        initial_count = _count_capsules()

        # 2. Start 3-minute companion interview (must stay draft-only, never persisted)
        r_start = client.post(
            "/api/drafts/start",
            json={"nickname": "小程", "preferred_theme": "starlight"},
        )
        assert r_start.status_code == 200, r_start.text
        start_data = r_start.json()
        draft_id = start_data["draft_id"]
        assert start_data["persisted"] is False
        assert start_data["duration_limit_seconds"] == 180

        turns = [
            "今天刚忙完毕业季的准备，在自习室喝了一杯热美式，心里有点累但还算踏实。",
            "要说遗憾的话，今年一直没抽出时间和家里人去一趟神农架。",
            "现在最期待明年工作能稳定下来，多攒点底气，身边重要的人都身体健康。",
            "如果十年后的自己看到这封信，别把工作排太满，记得常回家吃顿饭。",
        ]
        for idx, msg in enumerate(turns, start=1):
            r_chat = client.post(
                f"/api/drafts/{draft_id}/chat",
                json={"message": msg, "elapsed_seconds": idx * 32},
            )
            assert r_chat.status_code == 200, r_chat.text
            chat_data = r_chat.json()
            assert chat_data["persisted"] is False
            assert chat_data["reply"]
        assert _count_capsules() == initial_count, "Draft chat must NEVER persist to sealed DB"
        print("[PASS] 2. Multi-round 3-min companion interview & draft-only isolation")

        # 3. Organize faithful letter + verify free edit + draft memorial PNG
        r_org = client.post(f"/api/drafts/{draft_id}/organize", json={})
        assert r_org.status_code == 200, r_org.text
        org_data = r_org.json()
        assert org_data["persisted"] is False
        letter_body = org_data["letter_body"]
        assert len(letter_body) >= 20
        # Ensure at least core user meanings remain present (via LLM or fallback)
        anchors_text = " ".join(str(a) for a in org_data["faithful_anchors"]) + " " + letter_body
        assert any(k in anchors_text for k in ("热美式", "神农架", "身体健康", "回家")), (
            f"Letter lost user's original intent: {letter_body}"
        )

        # Free user edit
        edited_body = letter_body + "\n\n补充一句我自己改写的真话：2036年见，记得买束花给自己。"
        r_edit = client.put(
            f"/api/drafts/{draft_id}/letter",
            json={
                "title": "写给 2036 年的真实备忘",
                "letter_body": edited_body,
                "theme": "parchment",
                "nickname": "小程",
            },
        )
        assert r_edit.status_code == 200, r_edit.text
        assert "2036年见，记得买束花给自己" in r_edit.json()["letter_body"]

        r_prev = client.get(f"/api/drafts/{draft_id}/preview.png")
        assert r_prev.status_code == 200
        img_prev = Image.open(io.BytesIO(r_prev.content))
        assert img_prev.size == (900, 1180)
        assert _count_capsules() == initial_count, "Organizing/editing must NOT save capsule"
        print("[PASS] 3. Faithful letter organization, free edit & Pillow memorial preview")

        # 4. Seal gate: unconfirmed seal MUST fail; missing/short passcode MUST fail
        r_unconfirmed = client.post(
            "/api/capsules/seal",
            json={"draft_id": draft_id, "confirmed_seal": False, "passcode": "9527"},
        )
        assert r_unconfirmed.status_code == 400
        assert _count_capsules() == initial_count

        r_short_pass = client.post(
            "/api/capsules/seal",
            json={"draft_id": draft_id, "confirmed_seal": True, "passcode": "12"},
        )
        assert r_short_pass.status_code == 400
        assert _count_capsules() == initial_count

        r_seal = client.post(
            "/api/capsules/seal",
            json={"draft_id": draft_id, "confirmed_seal": True, "passcode": "9527"},
        )
        assert r_seal.status_code == 200, r_seal.text
        sealed = r_seal.json()
        created_capsule_id = sealed["capsule_id"]
        owner_token = sealed["owner_token"]
        assert sealed["persisted"] is True
        assert sealed["is_public"] is False
        assert sealed["public_consent"] is False
        assert sealed["visibility"] == "private"
        assert _count_capsules(created_capsule_id) == 1
        print("[PASS] 4. Explicit '本人确认封存' save gate & default private state")

        # 5. Red-line privacy enforcement & NFC / QR / Memorial verification
        r_anon = client.get(f"/api/capsules/{created_capsule_id}")
        assert r_anon.status_code == 403
        assert r_anon.json()["locked"] is True
        assert "letter_body" not in r_anon.json()

        r_anon_img = client.get(f"/api/capsules/{created_capsule_id}/memorial.png")
        assert r_anon_img.status_code == 403

        r_anon_nfc = client.get(f"/api/capsules/{created_capsule_id}/nfc")
        assert r_anon_nfc.status_code == 403

        r_pub_list = client.get("/api/public/capsules")
        assert r_pub_list.status_code == 200
        assert all(c["capsule_id"] != created_capsule_id for c in r_pub_list.json())

        # Wrong passcode fails
        r_bad_unlock = client.post(
            f"/api/capsules/{created_capsule_id}/unlock",
            json={"passcode": "0000"},
        )
        assert r_bad_unlock.status_code == 403

        # Correct passcode succeeds
        r_unlock = client.post(
            f"/api/capsules/{created_capsule_id}/unlock",
            json={"passcode": "9527"},
        )
        assert r_unlock.status_code == 200, r_unlock.text
        unlocked_data = r_unlock.json()
        new_owner_token = unlocked_data["owner_token"]
        assert "2036年见，记得买束花给自己" in unlocked_data["letter_body"]

        # Owner memorial image & QR & NFC NDEF payload & standalone NFC page
        r_mem = client.get(
            f"/api/capsules/{created_capsule_id}/memorial.png",
            headers={"X-Owner-Token": new_owner_token},
        )
        assert r_mem.status_code == 200
        mem_img = Image.open(io.BytesIO(r_mem.content))
        assert mem_img.size == (900, 1180)

        r_qr = client.get(f"/api/capsules/{created_capsule_id}/qr.png")
        assert r_qr.status_code == 200
        qr_img = Image.open(io.BytesIO(r_qr.content))
        assert qr_img.width > 100

        r_nfc_api = client.get(
            f"/api/capsules/{created_capsule_id}/nfc",
            headers={"X-Owner-Token": new_owner_token},
        )
        assert r_nfc_api.status_code == 200
        nfc_data = r_nfc_api.json()
        assert len(nfc_data["ndef_records"]) == 2
        assert nfc_data["ndef_records"][0]["type_code"] == "U"
        assert nfc_data["ndef_records"][1]["type_code"] == "T"
        assert nfc_data["total_bytes"] > 20
        assert f"/nfc/{created_capsule_id}" in nfc_data["nfc_url"]

        r_nfc_page = client.get(f"/nfc/{created_capsule_id}")
        assert r_nfc_page.status_code == 200
        assert "Mark 印 NFC" in r_nfc_page.text
        print("[PASS] 5. Owner-only lock, passcode unlock, NFC NDEF payload, QR & memorial PNG")

        # 6. Secondary consent required for public sharing
        # Without owner auth -> 403
        r_vis_noauth = client.post(
            f"/api/capsules/{created_capsule_id}/visibility",
            json={"is_public": True, "secondary_consent": True},
        )
        assert r_vis_noauth.status_code == 403

        # With owner auth, but without secondary_consent=True -> 400
        r_vis_nosec = client.post(
            f"/api/capsules/{created_capsule_id}/visibility",
            headers={"X-Owner-Token": new_owner_token},
            json={"is_public": True, "secondary_consent": False},
        )
        assert r_vis_nosec.status_code == 400

        # With owner auth + secondary_consent=True -> 200 & publicly visible
        r_vis_ok = client.post(
            f"/api/capsules/{created_capsule_id}/visibility",
            headers={"X-Owner-Token": new_owner_token},
            json={"is_public": True, "secondary_consent": True},
        )
        assert r_vis_ok.status_code == 200
        assert r_vis_ok.json()["is_public"] is True
        assert any(c["capsule_id"] == created_capsule_id for c in client.get("/api/public/capsules").json())
        assert client.get(f"/api/capsules/{created_capsule_id}").status_code == 200

        # Revoke back to private -> immediately locked again
        r_revoke = client.post(
            f"/api/capsules/{created_capsule_id}/visibility",
            headers={"X-Owner-Token": new_owner_token},
            json={"is_public": False, "secondary_consent": False},
        )
        assert r_revoke.status_code == 200
        assert r_revoke.json()["is_public"] is False
        assert client.get(f"/api/capsules/{created_capsule_id}").status_code == 403
        print("[PASS] 6. Secondary consent gate & instant privacy revocation verified")
        print("\nALL ACCEPTANCE TESTS PASSED!")
    finally:
        if created_capsule_id:
            with sqlite3.connect(capsule_app.DB_PATH) as conn:
                conn.execute("DELETE FROM capsules WHERE capsule_id = ?", (created_capsule_id,))
                conn.commit()
            cap_dir = capsule_app.CAPSULES_ASSET_DIR / created_capsule_id
            if cap_dir.exists():
                shutil.rmtree(cap_dir, ignore_errors=True)


if __name__ == "__main__":
    run_acceptance()
