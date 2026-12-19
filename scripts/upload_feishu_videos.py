"""Resumable Feishu Drive uploader for all 34 SAIG demo MP4s.
- Queries existing files in target folder so zero duplicates are created.
- Saves deliverables/feishu_video_links_34.json after EVERY single upload.
- Uses 3 steady parallel streams + 300s timeout + clean retries.
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import pathlib
import shutil
import subprocess
import sys
import threading

ROOT = pathlib.Path(r"g:\Workspace\SAGI大赛")
sys.path.insert(0, str(ROOT))
from portal.server import ORDERS

FOLDER_TOKEN = "VzANfrE8ylESRQd5lgkc4duBn7e"
OUT_JSON = ROOT / "deliverables" / "feishu_video_links_34.json"
LARK = shutil.which("lark-cli") or "lark-cli.cmd"
LOCK = threading.Lock()

env = dict(os.environ)
env["LARKSUITE_CLI_NO_UPDATE_NOTIFIER"] = "1"
env["LARKSUITE_CLI_NO_SKILLS_NOTIFIER"] = "1"


def list_existing() -> dict[str, dict]:
    """List files already uploaded into FOLDER_TOKEN so we skip duplicates."""
    existing: dict[str, dict] = {}
    # Seed from already-known successful uploads from earlier run
    seed = {
        "01": ("OeDPbq8d7ocnfuxwLAyc6AiZnnf", "https://pcnwtz7f285l.feishu.cn/file/OeDPbq8d7ocnfuxwLAyc6AiZnnf"),
        "02": ("DsWubdLGOobm9LxkBIDcmZyFn9e", "https://pcnwtz7f285l.feishu.cn/file/DsWubdLGOobm9LxkBIDcmZyFn9e"),
        "03": ("WytpbNHQboAJwvxcuUgcA1LKnEf", "https://pcnwtz7f285l.feishu.cn/file/WytpbNHQboAJwvxcuUgcA1LKnEf"),
        "04": ("NXU5bLHEvos4qix4XjfcVTbenZb", "https://pcnwtz7f285l.feishu.cn/file/NXU5bLHEvos4qix4XjfcVTbenZb"),
        "05": ("BfjebMUSmogVShx0y2NcLiusnKa", "https://pcnwtz7f285l.feishu.cn/file/BfjebMUSmogVShx0y2NcLiusnKa"),
        "06": ("OjzqbSw6poxs90xWsKPczfaCnCg", "https://pcnwtz7f285l.feishu.cn/file/OjzqbSw6poxs90xWsKPczfaCnCg"),
        "07": ("GMjkbkTXXoTydtx3Balc3Z0jnFQ", "https://pcnwtz7f285l.feishu.cn/file/GMjkbkTXXoTydtx3Balc3Z0jnFQ"),
        "09": ("DBZTbbgEaohVYBxT0IPc7qMfnZg", "https://pcnwtz7f285l.feishu.cn/file/DBZTbbgEaohVYBxT0IPc7qMfnZg"),
        "13": ("BKRgbETTSoWRa2xAtehcaoOtn4d", "https://pcnwtz7f285l.feishu.cn/file/BKRgbETTSoWRa2xAtehcaoOtn4d"),
    }
    for k, (tok, url) in seed.items():
        existing[k] = {"file_token": tok, "url": url}

    # Also query live Drive folder via lark-cli in case more finished right before timeout!
    try:
        r = subprocess.run(
            [LARK, "drive", "files", "list", "--as", "user", "--params", json.dumps({"folder_token": FOLDER_TOKEN, "page_size": 100}), "--json"],
            cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=30,
        )
        d = json.loads(r.stdout)
        if d.get("ok"):
            for item in (d.get("data") or {}).get("files") or []:
                nm = item.get("name", "")
                if nm.startswith("#") and len(nm) >= 3 and nm[1:3].isdigit():
                    oid = nm[1:3]
                    tok = item.get("token") or item.get("file_token") or ""
                    url = item.get("url") or (f"https://pcnwtz7f285l.feishu.cn/file/{tok}" if tok else "")
                    if tok:
                        existing[oid] = {"file_token": tok, "url": url}
    except Exception as e:
        print("LIST_WARN:", e, flush=True)

    # Also merge any existing JSON file
    if OUT_JSON.is_file():
        try:
            old = json.loads(OUT_JSON.read_text(encoding="utf-8"))
            for v in old.get("videos") or []:
                if v.get("ok") and v.get("file_token"):
                    existing[v["id"]] = {"file_token": v["file_token"], "url": v["url"]}
        except Exception:
            pass
    return existing


def save_progress(results_map: dict[str, dict]):
    ordered = [results_map[k] for k in sorted(results_map.keys(), key=int)]
    OUT_JSON.write_text(
        json.dumps(
            {
                "folder_token": FOLDER_TOKEN,
                "folder_url": f"https://pcnwtz7f285l.feishu.cn/drive/folder/{FOLDER_TOKEN}",
                "videos": ordered,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def upload_one(o: dict) -> dict:
    oid = o["id"].zfill(2)
    folder = ROOT / o["dir"]
    fname = f"order_{oid}_tuntun_demo.mp4" if 11 <= int(oid) <= 16 else f"{folder.name}_demo.mp4"
    rel_file = f"deliverables/videos/{fname}"
    clean_title = o["title"].replace("/", "-").replace("\\", "-").replace(":", "-")
    disp_name = f"{o['code']}_{clean_title}_演示视频.mp4"
    cmd = [
        LARK, "drive", "+upload",
        "--as", "user",
        "--folder-token", FOLDER_TOKEN,
        "--file", rel_file,
        "--name", disp_name,
        "--json",
    ]
    last_err = ""
    for attempt in range(3):
        try:
            r = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=300)
            try:
                d = json.loads(r.stdout)
            except Exception:
                d = {"ok": False, "raw": (r.stdout + r.stderr)[-200:]}
            if d.get("ok"):
                data = d.get("data") or {}
                ftok = data.get("file_token") or data.get("token") or ""
                url = data.get("url") or (f"https://pcnwtz7f285l.feishu.cn/file/{ftok}" if ftok else "")
                return {"id": oid, "code": o["code"], "title": o["title"], "mp4": fname, "name": disp_name, "file_token": ftok, "url": url, "ok": True}
            last_err = str(d)[:200]
        except subprocess.TimeoutExpired:
            last_err = f"timeout attempt {attempt+1}"
        except Exception as e:
            last_err = str(e)[:200]
    return {"id": oid, "code": o["code"], "title": o["title"], "mp4": fname, "name": disp_name, "ok": False, "error": last_err}


def main():
    existing = list_existing()
    ordered = sorted(ORDERS, key=lambda x: int(x["id"]))
    results_map: dict[str, dict] = {}
    todo = []
    for o in ordered:
        oid = o["id"].zfill(2)
        folder = ROOT / o["dir"]
        fname = f"order_{oid}_tuntun_demo.mp4" if 11 <= int(oid) <= 16 else f"{folder.name}_demo.mp4"
        clean_title = o["title"].replace("/", "-").replace("\\", "-").replace(":", "-")
        disp_name = f"{o['code']}_{clean_title}_演示视频.mp4"
        if oid in existing:
            results_map[oid] = {
                "id": oid,
                "code": o["code"],
                "title": o["title"],
                "mp4": fname,
                "name": disp_name,
                "file_token": existing[oid]["file_token"],
                "url": existing[oid]["url"],
                "ok": True,
            }
        else:
            todo.append(o)

    save_progress(results_map)
    print(f"ALREADY_UPLOADED: {len(results_map)}/34 | REMAINING_TODO: {len(todo)}", flush=True)

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(upload_one, o): o["code"] for o in todo}
        for fut in concurrent.futures.as_completed(futs):
            res = fut.result()
            with LOCK:
                results_map[res["id"]] = res
                save_progress(results_map)
                ok_so_far = sum(1 for v in results_map.values() if v.get("ok"))
            status = "OK" if res["ok"] else f"FAIL({res.get('error')})"
            print(f"  [{ok_so_far:2d}/34] {res['code']} {status} -> {res.get('url', '')}", flush=True)

    ok_cnt = sum(1 for v in results_map.values() if v.get("ok"))
    print(f"FEISHU_UPLOAD_COMPLETE: {ok_cnt}/34", flush=True)


if __name__ == "__main__":
    main()
