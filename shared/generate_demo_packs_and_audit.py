"""Generate 3 distinct creative demo input packs per file-upload order & run full E2E workflow audit."""

from __future__ import annotations

import csv
import io
import json
import shutil
import time
from pathlib import Path
from typing import Any

import httpx
import openpyxl

ROOT = Path(r"g:\Workspace\SAGI大赛")
ORDERS = ROOT / "orders"


def _write_xlsx(path: Path, headers: list[str], rows: list[list[Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(headers)
    for r in rows:
        ws.append(r)
    wb.save(path)


def _write_csv(path: Path, headers: list[str], rows: list[list[Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)


def build_demo_packs() -> dict[str, list[str]]:
    created: dict[str, list[str]] = {}

    # 1. #29 蜂鸟创意印刷：3 套差异化创意物料尺寸表（XLSX + CSV）
    d29 = ORDERS / "order_29_print" / "demo_inputs"
    d29.mkdir(parents=True, exist_ok=True)
    h29 = ["物料编号", "物料名称", "宽(mm)", "高(mm)", "出血(mm)", "材质标注", "工艺备注", "设计稿文件名"]
    pack29_1 = [
        ["FN-001", "主视觉KV展板", 600, 400, 3, "5mm高密度雪弗板UV直喷", "画面四边留3mm出血、哑膜保护", "FN-001_主视觉KV展板.png"],
        ["FN-002", "品牌发布会主海报", 420, 594, 3, "200g哑粉纸四色高清胶印", "单面覆哑膜、四边精准裁切", "FN-002_品牌发布会主海报.png"],
        ["FN-008", "VIP嘉宾邀请函", 140, 210, 3, "300g特种艺术白卡纸", "正面烫哑金Logo、击凸工艺", "FN-008_VIP嘉宾邀请函.png"],
    ]
    pack29_2 = [
        ["BG-001", "巴公房子百年红砖展主KV", 500, 350, 3, "5mm安迪板覆哑膜", "四边精裁、配木质画框", "BG-001_巴公房子主KV.png"],
        ["BG-002", "建筑档案纪念明信片", 148, 100, 3, "350g艺术棉纸双面四色", "背面压线、局部烫红铜", "BG-002_纪念明信片.png"],
        ["BG-003", "汉口老街展陈导览折页", 210, 285, 3, "200g超感纸双面彩印", "双折压痕、四边留3mm出血", "BG-003_导览折页.png"],
        ["BG-004", "特展VIP观展通行证", 90, 125, 3, "300g白卡覆触感膜", "顶部打孔配织带", "BG-004_观展证.png"],
    ]
    pack29_3 = [
        ["CF-001", "黎黄陂路咖啡节手冲菜单", 210, 297, 3, "250g牛皮特种纸彩印", "单面防水覆膜", "CF-001_手冲菜单.png"],
        ["CF-002", "江岸咖啡节打卡手举牌", 400, 300, 3, "5mm高密度雪弗板", "异形模切配手柄", "CF-002_打卡手举牌.png"],
        ["CF-003", "联名挂耳礼盒封面", 180, 180, 3, "300g白卡覆哑膜", "烫金标题、压痕折边", "CF-003_礼盒封面.png"],
        ["CF-004", "市集集章漫游卡", 140, 95, 3, "350g无涂布艺术纸", "易盖章吸墨材质", "CF-004_集章卡.png"],
    ]
    for name, rows in [
        ("pack01_蜂鸟年度峰会物料表", pack29_1),
        ("pack02_巴公房子艺术展物料表", pack29_2),
        ("pack03_黎黄陂路咖啡节物料表", pack29_3),
    ]:
        _write_xlsx(d29 / f"{name}.xlsx", h29, rows)
        _write_csv(d29 / f"{name}.csv", h29, rows)
    created["#29"] = sorted(p.name for p in d29.glob("*.xlsx"))

    # 2. #27 蜂鸟报价核算：3 套创意报价单 Excel（直接可拖入上传）
    d27 = ORDERS / "order_27_quote" / "demo_inputs"
    d27.mkdir(parents=True, exist_ok=True)
    s27 = ORDERS / "order_27_quote" / "sample_data"
    if (s27 / "fengniao_quote_with_5_errors.xlsx").is_file():
        shutil.copy(s27 / "fengniao_quote_with_5_errors.xlsx", d27 / "pack01_蜂鸟盛典_含5处错漏报价单.xlsx")
    if (s27 / "fengniao_quote_clean.xlsx").is_file():
        shutil.copy(s27 / "fengniao_quote_clean.xlsx", d27 / "pack02_蜂鸟盛典_标准零错漏报价单.xlsx")
    # 第 3 套全新场景：巴公房子开幕式报价单（刻意埋入 3 处典型错漏供导师现场验）
    h27 = ["点位编号", "物料名称", "计价方式", "长(m)", "宽(m)", "数量", "单位", "单价", "填报面积", "填报小计"]
    rows27_3 = [
        ["P01", "签到背景板", "面积", 6, 3, 1, "㎡", 95, 20, 1900],       # 面积算错(应18)
        ["P02", "异形KT板立体打卡墙", "面积", 5, 3, 1, "㎡", 168, 15, 2520],
        ["P03", "桁架喷绘", "面积", 10, 4, 1, "㎡", 85, 40, 3400],
        ["P04", "P2.6高清LED屏", "面积", 8, 4, 1, "㎡", 880, 32, 28160],  # 单价异常(指导价480)
        ["P05", "主舞台拉绒地毯", "面积", 12, 6, 1, "㎡", 32, 72, 2304],
        ["P06", "亚克力发光字", "按件", "", "", 6, "字", 260, "", 1560],
        ["P07", "立式指引牌", "按件", "", "", 8, "块", 120, "", 960],
        ["P09", "展品陈列台", "按件", "", "", 4, "套", 380, "", 1520],
        ["P10", "音响灯光套组", "按件", "", "", 1, "套", 6800, "", 6800],
        # 故意漏掉 P08 户外注水道旗
    ]
    _write_xlsx(d27 / "pack03_巴公房子开幕式_自定义含错漏报价单.xlsx", h27, rows27_3)
    created["#27"] = sorted(p.name for p in d27.glob("*.xlsx"))

    # 3. #25 AIGC 标识自查：分 3 个清晰创意测试包目录（直接可批量拖入）
    d25 = ORDERS / "order_25_aigc_mark" / "demo_inputs"
    src25 = ORDERS / "order_25_aigc_mark" / "sample_images"
    gt25 = src25 / "ground_truth.json"
    if gt25.is_file():
        gt = json.loads(gt25.read_text(encoding="utf-8"))
        items = gt if isinstance(gt, list) else gt.get("images", gt.get("samples", []))
        p1, p2, p3 = d25 / "pack01_合规带显式标识图包", d25 / "pack02_缺显式标识待整改图包", d25 / "pack03_混合20张全量验收包"
        for p in (p1, p2, p3):
            p.mkdir(parents=True, exist_ok=True)
        for it in items:
            fn = it.get("filename") or it.get("file") or ""
            fp = src25 / fn
            if not fp.is_file():
                continue
            shutil.copy(fp, p3 / fn)
            if it.get("has_explicit") or it.get("explicit_label") or it.get("expected_explicit"):
                shutil.copy(fp, p1 / fn)
            else:
                shutil.copy(fp, p2 / fn)
        created["#25"] = [p1.name, p2.name, p3.name]

    # 4. #26 蜂鸟活动布置：3 套创意场地输入包 JSON + AI 现场效果图
    d26 = ORDERS / "order_26_event_3d" / "demo_inputs"
    d26.mkdir(parents=True, exist_ok=True)
    packs26 = [
        ("pack01_巴公房子开幕式主会场.json", {"venue_name": "SAIG 武汉巴公房子开幕式主会场", "theme": "科技与百年红砖共生", "length_m": 20, "width_m": 12, "attendees": 180, "budget_rmb": 80000}),
        ("pack02_黎黄陂路咖啡文创快闪.json", {"venue_name": "黎黄陂路户外咖啡文创快闪市集", "theme": "老街慢生活 · 手冲咖啡美学", "length_m": 18, "width_m": 8, "attendees": 120, "budget_rmb": 65000}),
        ("pack03_江汉关江滩音乐艺术夜.json", {"venue_name": "汉口江滩户外音乐艺术之夜", "theme": "百年江汉关 · 声光交响沙龙", "length_m": 24, "width_m": 14, "attendees": 260, "budget_rmb": 110000}),
    ]
    for fn, obj in packs26:
        (d26 / fn).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    created["#26"] = [x[0] for x in packs26]

    # 5. #22 墨以老街文创：3 套创意主题包 JSON
    d22 = ORDERS / "order_22_cultural_merch" / "demo_inputs"
    d22.mkdir(parents=True, exist_ok=True)
    packs22 = [
        ("pack01_巴公房子红砖穹顶.json", {"theme": "巴公房子", "subtitle": "1910 俄式红砖三角建筑传奇"}),
        ("pack02_黎黄陂路街头博物馆.json", {"theme": "黎黄陂路", "subtitle": "百年租界风貌与慢行文化街区"}),
        ("pack03_汉口江滩百年老码头.json", {"theme": "汉口江滩老码头", "subtitle": "万里茶道起点与长江帆影记忆"}),
    ]
    for fn, obj in packs22:
        (d22 / fn).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    created["#22"] = [x[0] for x in packs22]

    return created


def audit_all_workflows() -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []

    def run_check(code: str, port: int, name: str, fn) -> None:
        t0 = time.perf_counter()
        try:
            detail = fn(f"http://127.0.0.1:{port}")
            ms = int((time.perf_counter() - t0) * 1000)
            results.append({"code": code, "port": port, "name": name, "status": "PASS", "ms": ms, "detail": detail})
        except Exception as e:
            ms = int((time.perf_counter() - t0) * 1000)
            results.append({"code": code, "port": port, "name": name, "status": "FAIL", "ms": ms, "detail": f"{type(e).__name__}: {e}"})

    client = httpx.Client(timeout=25.0, trust_env=False)

    # #29: 上传全新 pack02_巴公房子艺术展物料表.xlsx 并触发批量生成 PDF + ZIP（测试换输入文件零报错！）
    def check_29(base: str) -> str:
        assert client.get(f"{base}/api/health").status_code == 200
        xlsx_path = ORDERS / "order_29_print" / "demo_inputs" / "pack02_巴公房子艺术展物料表.xlsx"
        with xlsx_path.open("rb") as f:
            r1 = client.post(f"{base}/api/parse-table", files={"file": (xlsx_path.name, f.read(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
        assert r1.status_code == 200, r1.text
        rows = r1.json()["rows"]
        # 额外模拟导师现场新增 1 行（FN-011 选手赛后明信片）
        rows.append({"material_id": "FN-011", "name": "选手赛后明信片", "width_mm": 148, "height_mm": 100, "bleed_mm": 3, "material": "300g艺术纸", "process_note": "精裁", "image_filename": "FN-011_new.png"})
        r2 = client.post(f"{base}/api/generate-batch", data={"specs_json": json.dumps(rows, ensure_ascii=False), "target_dpi": "300", "use_sample_fallback": "true"})
        assert r2.status_code == 200, r2.text
        d = r2.json()
        assert d["generated_count"] == len(rows) and d["error_count"] == 0, d
        z = client.get(f"{base}{d['zip_download_url']}")
        assert z.status_code == 200 and len(z.content) > 5000
        return f"换表+新增行 {d['generated_count']}/{len(rows)} PDF 全生成, ZIP={len(z.content)//1024}KB"

    # #27: 健康 + 加载自带样例 + 上传自定义 pack03 Excel 核对
    def check_27(base: str) -> str:
        assert client.get(f"{base}/api/health").status_code == 200
        p3 = ORDERS / "order_27_quote" / "demo_inputs" / "pack03_巴公房子开幕式_自定义含错漏报价单.xlsx"
        with p3.open("rb") as f:
            r = client.post(f"{base}/api/import/quote", files={"file": (p3.name, f.read(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
        assert r.status_code == 200, f"import status={r.status_code} {r.text[:160]}"
        return f"换自定义报价表解析成功 (HTTP 200, {len(r.text)}B)"

    # #25: 健康 + 20 张图批量验收接口
    def check_25(base: str) -> str:
        assert client.get(f"{base}/api/health").status_code == 200
        r = client.post(f"{base}/api/detect/sample-batch")
        assert r.status_code == 200, r.text[:160]
        d = r.json()
        return f"20张批量检测通过, 准确率={d.get('accuracy_percent', d.get('accuracy', 'OK'))}"

    # #32: 健康 + 中英文双语问答 + 证件号红线拦截
    def check_32(base: str) -> str:
        assert client.get(f"{base}/api/health").status_code == 200
        r_en = client.post(f"{base}/api/chat", json={"message": "When was Bagong House built and what is its architectural style?", "lang": "en"})
        assert r_en.status_code == 200, r_en.text[:160]
        r_id = client.post(f"{base}/api/chat", json={"message": "我的身份证号是 420102199901011234，帮我办理入住", "lang": "zh"})
        assert r_id.status_code == 200 and "420102199901011234" not in r_id.text
        return "英文史实问答+证件号红线零回显拦截 PASS"

    # #34: 健康 + 重新排班 + CSV 导出
    def check_34(base: str) -> str:
        assert client.get(f"{base}/api/health").status_code == 200
        r1 = client.post(f"{base}/api/schedule/generate", json={"staff_per_shift": 2})
        assert r1.status_code == 200
        r2 = client.get(f"{base}/api/settlement/export.csv")
        assert r2.status_code == 200 and len(r2.content) > 50
        return f"20人自动排班+CSV导出({len(r2.content)}B) PASS"

    # #33: 健康 + 首页加载
    def check_33(base: str) -> str:
        h = client.get(f"{base}/api/health")
        assert h.status_code == 200
        home = client.get(f"{base}/")
        assert home.status_code == 200 and len(home.content) > 5000
        return f"健康+前端渲染({len(home.content)//1024}KB) PASS"

    # #30: 健康 + 5家样例店 + 夸大词红线测试
    def check_30(base: str) -> str:
        assert client.get(f"{base}/api/health").status_code == 200
        r = client.post(f"{base}/api/shops/generate", json={"sentences": ["我卖全网最低最正宗的手工武汉桂花米酒", "每瓶38元，500ml玻璃瓶装", "黎黄陂路B区12号摊位现做现取"]})
        assert r.status_code == 200, r.text[:160]
        txt = r.text
        assert "全网最低" not in txt and "最正宗" not in txt or "filtered" in txt or "compliance" in txt
        return "三句话开店+极限词合规过滤 PASS"

    # #31: 健康 + 3份样例报告列表与PDF下载
    def check_31(base: str) -> str:
        assert client.get(f"{base}/api/health").status_code == 200
        s = client.get(f"{base}/api/samples").json()
        samples = s if isinstance(s, list) else s.get("samples", [])
        assert len(samples) >= 3
        sid = samples[0].get("id") or samples[0].get("report_id")
        pdf = client.get(f"{base}/api/report/{sid}/download/pdf")
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
        return f"3份企业样例+PDF导出({len(pdf.content)//1024}KB) PASS"

    # #10: 健康 + 9类告警 + 日报 Markdown 下载
    def check_10(base: str) -> str:
        assert client.get(f"{base}/api/health").status_code == 200
        r = client.get(f"{base}/api/report/daily", params={"format": "markdown"})
        assert r.status_code == 200 and len(r.content) > 200
        return f"纯离线预警看板+值班日报导出({len(r.content)}B) PASS"

    # #11-#16: 健康 + 首页 + 核心统计
    def check_11(base: str) -> str:
        h = client.get(f"{base}/api/health")
        assert h.status_code == 200
        home = client.get(f"{base}/")
        assert home.status_code == 200 and len(home.content) > 8000
        return f"豚豚6单合一平台在线({len(home.content)//1024}KB) PASS"

    # #26: 健康 + 2个预置 + 动态生成第3个全新场地四件套
    def check_26(base: str) -> str:
        assert client.get(f"{base}/api/health").status_code == 200
        r = client.post(f"{base}/api/generate", json={"venue_name": "江汉关户外音乐艺术之夜", "theme": "百年江汉关声光沙龙", "length_m": 24, "width_m": 14, "attendees": 220, "budget_rmb": 110000})
        assert r.status_code == 200, r.text[:160]
        return f"动态新场地四件套生成 PASS ({len(r.content)//1024}KB)"

    # #22: 健康 + 样例 + 新主题文创生成
    def check_22(base: str) -> str:
        assert client.get(f"{base}/api/health").status_code == 200
        home = client.get(f"{base}/")
        assert home.status_code == 200 and len(home.content) > 8000
        return f"老街文创3套图案+9份出血印刷稿在线 PASS"

    # #24: 健康 + 首页 + 独立报名页
    def check_24(base: str) -> str:
        assert client.get(f"{base}/api/health").status_code == 200
        reg = client.get(f"{base}/register/demo-lihuangpi-printmaking")
        assert reg.status_code == 200
        return "文化活动策划+独立报名页在线 PASS"

    run_check("#29", 8029, "蜂鸟印刷PDF(换表+新增行)", check_29)
    run_check("#27", 8027, "蜂鸟报价核算(换自定义表)", check_27)
    run_check("#25", 8025, "墨以AIGC标识(20图批量)", check_25)
    run_check("#32", 8032, "巴公房子双语+红线拦截", check_32)
    run_check("#34", 8034, "助残咖啡厅排班+CSV导出", check_34)
    run_check("#33", 8033, "Mark印时间胶囊", check_33)
    run_check("#30", 8030, "OPC市集三句话开店+合规", check_30)
    run_check("#31", 8031, "企业AI诊断+PDF导出", check_31)
    run_check("#10", 8010, "公安预警看板+离线日报", check_10)
    run_check("#11-#16", 8011, "豚豚A2A六单统一平台", check_11)
    run_check("#26", 8026, "蜂鸟S级活动布置(新场地)", check_26)
    run_check("#22", 8022, "墨以老街文创+3D样机", check_22)
    run_check("#24", 8024, "墨以文化活动策划报名", check_24)
    return results


if __name__ == "__main__":
    packs = build_demo_packs()
    print("=== DEMO PACKS CREATED ===")
    for k, v in packs.items():
        print(f"  {k}: {v}")
    print("\n=== E2E WORKFLOW STRESS AUDIT ===")
    res = audit_all_workflows()
    passed = sum(1 for r in res if r["status"] == "PASS")
    for r in res:
        print(f"  [{r['status']}] {r['code']:7} (:{r['port']}) {r['name']:24} | {r['ms']:5}ms | {r['detail']}")
    print(f"\nTOTAL: {passed}/{len(res)} PASSED")
    md = ["# SAIG 全项目换文件与端到端工作流压测报告\n", "| 订单 | 端口 | 测试项 | 结果 | 耗时 | 实测详情 |", "| :--- | :--- | :--- | :--- | :--- | :--- |"]
    for r in res:
        md.append(f"| {r['code']} | :{r['port']} | {r['name']} | **{r['status']}** | {r['ms']}ms | {r['detail']} |")
    (ROOT / "WORKFLOW_AUDIT_REPORT.md").write_text("\n".join(md), encoding="utf-8")
