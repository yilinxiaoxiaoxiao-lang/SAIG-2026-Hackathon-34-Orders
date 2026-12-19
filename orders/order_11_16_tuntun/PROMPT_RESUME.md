Continue building the project in this working directory (`g:\Workspace\SAGI大赛\orders\order_11_16_tuntun`).
First, read `PROMPT.md` with UTF-8 encoding (`Get-Content PROMPT.md -Encoding utf8`) so you have the full specification without any encoding loss.
The previous run was interrupted after completing:
- `generate_data.py`
- `data/students.json` (26 students)
- `data/orders_history.json` (240 orders)
- `core/credit_fraud.py`
- `core/state.py`
- `core/escrow_ledger.py`

Reuse those existing files (inspect them first so interfaces match cleanly), and implement all remaining deliverables from `PROMPT.md`:
1. `core/privacy_guard.py` (#12: policy CRUD, multi-layer defense, anti-harassment 3 features, 15/15 redteam zero-leak)
2. `core/matcher.py` (#15: weighted scoring with readable reasons, max 3 per round, 10-case stress test avg <= 3.0 rounds)
3. `core/a2a_engine.py` (#11: NL parse, >=3 tuntun A2A negotiation, owner confirm, complete + review + escrow linkage)
4. `core/diary_studio.py` (#16: 3 distinct personalities, 3 preset samples, diary generation, Pillow 750x1100 PNG share card with Windows Chinese font `msyhbd.ttc`/`msyh.ttc` and bottom redline notice)
5. `app.py` (FastAPI on `0.0.0.0:8011`, `GET /api/health`, all 6 modules APIs, serving `static/index.html`)
6. `static/index.html` (clean modern 6-tab UI covering #11-#16, including SVG state flow diagram for #13, 15-attack redteam button for #12, fraud highlights + credit redline for #14, 10-case stress test for #15, diary preview + PNG download + non-commercial redline for #16)
7. `A2A_PROTOCOL.md`, `ONE_PAGER.md`, `DEMO_SCRIPT_5MIN.md`
8. `test_acceptance.py` (comprehensive automated verification using `fastapi.testclient.TestClient` for all #11-#16 criteria)

Finally, run:
- `python -m py_compile app.py generate_data.py core/state.py core/credit_fraud.py core/escrow_ledger.py core/privacy_guard.py core/matcher.py core/a2a_engine.py core/diary_studio.py test_acceptance.py`
- `python test_acceptance.py`
Make sure every single check passes with exit code 0.
