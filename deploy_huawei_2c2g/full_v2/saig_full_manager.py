"""SAIG Full 30-Service Cloud Supervisor (Portal :8000 + T01-T06 :8001-:8034)."""
import os
import signal
import subprocess
import sys
import time
from http.client import HTTPConnection
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERVICE = "saig-full.service"

SPECS = [
    (8000, "portal", "server:app"),
    (8001, "orders/order_01_crowd_risk", "app:app"),
    (8002, "orders/order_02_traffic_flow", "app:app"),
    (8003, "orders/order_03_fall_detect", "__script__:app.py"),
    (8004, "orders/order_04_fight_detect", "app:app"),
    (8005, "orders/order_05_gathering", "app:app"),
    (8006, "orders/order_06_knife_detect", "app:app"),
    (8007, "orders/order_07_cross_cam_trace", "app:app"),
    (8008, "orders/order_08_mask_package", "__script__:app.py"),
    (8009, "orders/order_09_text_search_img", "app:app"),
    (8010, "orders/order_10_police_board", "app:app"),
    (8011, "orders/order_11_16_tuntun", "app:app"),
    (8017, "orders/order_17_noodle_order", "app:app"),
    (8018, "orders/order_18_voice_ledger", "app:app"),
    (8019, "orders/order_19_review_reply", "app:app"),
    (8020, "orders/order_20_noodle_posters", "app:app"),
    (8021, "orders/order_21_loyalty", "app:app"),
    (8022, "orders/order_22_cultural_merch", "app:app"),
    (8023, "orders/order_23_old_street_story", "app:app"),
    (8024, "orders/order_24_event_plan", "app:app"),
    (8025, "orders/order_25_aigc_mark", "app:app"),
    (8026, "orders/order_26_event_3d", "app:app"),
    (8027, "orders/order_27_quote", "app:app"),
    (8028, "orders/order_28_site_checkin", "app:app"),
    (8029, "orders/order_29_print", "app:app"),
    (8030, "orders/order_30_opc_shop", "app:app"),
    (8031, "orders/order_31_ai_diag", "app:app"),
    (8032, "orders/order_32_bagong", "app:app"),
    (8033, "orders/order_33_capsule", "app:app"),
    (8034, "orders/order_34_cafe_shift", "app:app"),
]


def active_specs():
    for port, rel, entry in SPECS:
        folder = ROOT / rel
        if folder.is_dir():
            yield port, folder, entry


def supervise():
    env = dict(
        os.environ,
        MALLOC_ARENA_MAX="2",
        OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        NUMEXPR_NUM_THREADS="1",
        ORT_NUM_THREADS="1",
        PYTHONUNBUFFERED="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONPATH=str(ROOT),
        PYTHONUTF8="1",
        SAIG_BIND_ALL="1",
        NO_PROXY="127.0.0.1,localhost",
    )
    children = {}
    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    specs = list(active_specs())
    retry = {p: 0.0 for p, _, _ in specs}
    failures = {p: 0 for p, _, _ in specs}
    started = {p: 0.0 for p, _, _ in specs}

    try:
        while not stopping:
            for port, folder, entry in specs:
                if stopping:
                    break
                now = time.monotonic()
                proc = children.get(port)
                if proc is not None:
                    if proc.poll() is None:
                        continue
                    failures[port] = 1 if now - started[port] > 60 else min(6, failures[port] + 1)
                    retry[port] = now + 2 ** failures[port]
                    print(port, "exited", proc.returncode, "retry in", 2 ** failures[port], flush=True)
                    del children[port]
                if now < retry[port]:
                    continue
                if entry.startswith("__script__:"):
                    cmd = [sys.executable, entry.split(":", 1)[1]]
                else:
                    cmd = [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        entry,
                        "--host",
                        "0.0.0.0",
                        "--port",
                        str(port),
                        "--workers",
                        "1",
                        "--no-access-log",
                        "--no-proxy-headers",
                    ]
                children[port] = subprocess.Popen(cmd, cwd=folder, env=env)
                started[port] = now
                print(port, folder.name, children[port].pid, flush=True)
                time.sleep(0.55)
            time.sleep(0.5)
    finally:
        for proc in children.values():
            if proc.poll() is None:
                proc.terminate()
        end = time.monotonic() + 15
        for proc in children.values():
            try:
                proc.wait(timeout=max(0, end - time.monotonic()))
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def check():
    ok_cnt = 0
    total = 0
    for port, folder, _ in active_specs():
        total += 1
        conn = HTTPConnection("127.0.0.1", port, timeout=4)
        try:
            conn.request("GET", "/")
            res = conn.getresponse()
            ok = res.status in (200, 302, 307) and (res.status != 200 or bool(res.read(64)))
        except Exception:
            ok = False
        finally:
            conn.close()
        print(f"{port} {folder.name:28s} {'OK' if ok else 'FAILED'}")
        if ok:
            ok_cnt += 1
    print(f"SUMMARY: {ok_cnt}/{total} OK")
    return 0 if ok_cnt == total else 1


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) == 2 else "status"
    if action == "run":
        supervise()
    elif action == "check":
        sys.exit(check())
    elif action in ("start", "stop", "restart", "status"):
        rc = subprocess.call(["systemctl", action, SERVICE, "--no-pager"])
        if action == "status":
            rc = check() or rc
        sys.exit(rc)
    else:
        sys.exit("usage: start | stop | restart | status | check | run")
