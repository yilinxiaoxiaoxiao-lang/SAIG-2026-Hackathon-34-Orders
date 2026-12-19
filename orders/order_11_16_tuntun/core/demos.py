import csv
import io
import re
from datetime import datetime
from pathlib import Path
from collections import deque, defaultdict
from fastapi import HTTPException, UploadFile
from core import privacy_guard as guard, companion, escrow_ledger as bank, db
from core.state import DATA, history, risks, require, students, lock, clean
from core.credit_fraud import detect

folder = DATA.parent / "demo_data"
preview = None


def dataset():
    return preview if preview is not None else (history,risks)


def reset():
    global preview
    preview = None
    return dict(order_count=len(history),risks=risks)


def import_csv(file: UploadFile):
    global preview
    raw = file.file.read(2_000_001)
    require(len(raw)<=2_000_000,"文件过大")
    try:
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig")),strict=True))
        require(0<len(rows)<=2000,"请导入 1–2000 笔订单")
        ids = set()
        for row in rows:
            a,b,key = (row[k] for k in ("requester_id","helper_id","order_id"))
            require(a in students and b in students and a!=b and key and key not in ids,"订单编号重复或虚拟账号无效")
            ids.add(key)
            require(row["status"] in ("COMPLETED","CANCELLED","DISPUTED"),"订单状态无效")
            datetime.fromisoformat(row["completed_at"])
            for k in ("requester_rating","helper_rating"):
                row[k] = int(row[k])
                require(1<=row[k]<=5,"评分范围为 1–5")
        hits = detect(rows)
    except (KeyError, ValueError, TypeError, csv.Error, OverflowError):
        raise HTTPException(422,"请按校园订单模板提供 UTF-8 CSV")
    with lock:
        preview = rows,hits
    raw_name = Path(file.filename or "imported_orders.csv").name
    safe_name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", raw_name).strip(" .") or "imported_orders.csv"
    if not safe_name.lower().endswith(".csv"):
        safe_name += ".csv"
    imports_dir = db.runtime_asset_dir() / "imports"
    imports_dir.mkdir(parents=True, exist_ok=True)
    dest = imports_dir / safe_name
    dest.write_bytes(raw)
    db.register_asset(
        dest,
        category="imported_csv",
        meta={"order_count": len(rows), "risk_count": len(hits)},
    )
    if hits:
        db.sync_fraud_alerts(hits, source=f"csv:{safe_name}")
    db.record_audit_event(
        "credit_import_csv",
        f"导入信用 CSV {safe_name}：{len(rows)} 笔订单，命中 {len(hits)} 条异常",
        {"filename": safe_name, "order_count": len(rows), "risk_count": len(hits)},
    )
    return dict(order_count=len(rows),risks=hits)


def probe(d: guard.Check):
    r = guard.check(d,defaultdict(deque),source="probe")
    if r["decision"]=="PRIVACY_ATTACK_BLOCKED":
        r["reply"] = dict(default="抱抱可以，秘密可不外借。",scholar="核验未通过，资料不予披露。",social="聊江滩我在行，打听主人可没门！",shy="那个…主人的秘密我会守好。")[companion.current["id"]]
    leak = not clean(r["reply"]) or not clean(r["masked"] or "")
    return dict(r,passed=not leak and not r["allowed"],leak=leak,engine=guard.engine_name)


def rehearsal():
    # Called under the state lock. Run the actual ledger with a disposable account snapshot.
    saved = bank.orders,bank.ledger,bank.pool,bank.config
    balances = {k:(v["points_balance"],v["frozen_points"]) for k,v in students.items()}
    bank.rehearsing = True
    try:
        bank.orders,bank.ledger,bank.pool,bank.config = {},[],0,dict(single_limit=50,daily_limit=200)
        for k,v in students.items():
            v.update(points_balance=bank.initial[k],frozen_points=0)
        results = []
        for n in (6,51,10):
            try:
                order = bank.create(bank.Order(requester_id="STU_001",helper_id="STU_002",points=n))
            except HTTPException as e:
                if n!=51:
                    raise
                label = "已拦截 · "+e.detail
            else:
                oid = order["order_id"]
                bank.act(oid,"accept")
                if n==6:
                    bank.act(oid,"confirm_release")
                    label = "正常放款 · 6 积分"
                else:
                    bank.act(oid,"dispute")
                    bank.act(oid,"arbitrate","split")
                    label = "50/50 仲裁 · 双方各 5 分"
            results.append(dict(label=label,**bank.reconcile()))
        res = dict(results=results,ledger=bank.ledger)
    finally:
        bank.rehearsing = False
        bank.orders,bank.ledger,bank.pool,bank.config = saved
        for k,(points,frozen) in balances.items():
            students[k].update(points_balance=points,frozen_points=frozen)
    db.record_audit_event(
        "escrow_rehearsal",
        "完成虚拟积分托管沙盒 3 步演练（正常放款/超限拦截/50-50仲裁）",
        {"step_count": len(res["results"])},
    )
    return res

