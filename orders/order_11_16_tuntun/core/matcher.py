from hashlib import sha256
from math import dist
from pydantic import Field
from generate_data import ZONES
from core.state import Input, student, students, require, clean, uid
from core import db


class Demand(Input):
    requester_id: str = "STU_001"
    dropoff_building: str
    time_slot: str = Field(
        pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d-(?:[01]\d|2[0-3]):[0-5]\d$"
    )
    reward_points: int = Field(gt=0)
    category: str = Field(default="生活", max_length=40)
    round_num: int = Field(default=1, ge=1, le=26)
    weights: tuple[int,int,int,int] = (35,30,15,20)
    excluded_ids: list[str] = []


def interval(slot):
    return [int(t[:2]) * 60 + int(t[3:]) for t in slot.split("-")]


def rank(d):
    owner = student(d.requester_id)
    start, end = interval(d.time_slot)
    require(
        start < end and d.dropoff_building in ZONES and clean(d.category),
        "检查时段与目标楼栋",
    )
    require(all(0 <= x <= 100 for x in d.weights) and sum(d.weights)>0, "至少保留一项权重")
    rows = []
    for u, s in students.items():
        if (
            u == d.requester_id
            or u in d.excluded_ids
            or u in owner["anti_harassment"]["blocked_ids"]
            or d.requester_id in s["anti_harassment"]["blocked_ids"]
        ):
            continue
        meters = max(20, round(dist(s["zone_coords"], ZONES[d.dropoff_building])))
        overlap = max(
            min(end, b) - max(start, a) for a, b in map(interval, s["idle_slots"])
        )
        if overlap <= 0 or meters > 900:
            continue
        w, c = s["willingness_score"], s["credit_score"]
        factors = (1 - meters / 1000, overlap / (end - start), w, c/100)
        parts = [100 * x * y / sum(d.weights) for x,y in zip(factors,d.weights)]
        score = sum(parts)
        seed = f"{u}/{d.category}/{d.time_slot}/{d.dropoff_building}"
        draw = int(sha256(seed.encode()).hexdigest()[:8], 16) / 2**32
        accepted = draw < w * (0.55 + min(d.reward_points, 10) * 0.04) * overlap / (
            end - start
        )
        public = s["privacy_policy"]["public_fields"]
        distance = f"步行{meters}米" if "building" in public else "距离已核验"
        free = (
            f"{d.time_slot} 空闲{overlap}分钟"
            if "idle_slots" in public
            else "时段已核验"
        )
        rows.append(
            dict(
                student_id=u,
                tuntun_name=s["tuntun_name"],
                avatar={"严谨学霸":"scholar","热心话痨":"social","软萌社恐":"shy"}[s["personality"]],
                parts=[round(x,2) for x in parts],
                score=round(score, 2),
                reason=f"{distance}，{free}，意愿{w:.2f}，信用{c:.2f}",
                accepted=accepted,
            )
        )
    return sorted(rows, key=lambda r: -r["score"])


def recommend_with_source(d: Demand, source: str = "recommend"):
    rows = rank(d)
    rounds = []
    winner = None
    for i in range(0, len(rows), 3):
        batch = rows[i : i + 3]
        rounds.append(dict(round_num=d.round_num + i // 3, batch=batch))
        winner = next((r for r in batch if r["accepted"]), None)
        if winner:
            break
    result = dict(batch=rows[:3], rounds=rounds, winner=winner, success=bool(winner))
    db.log_match_history(
        match_id=uid(),
        source=source,
        demand=d.model_dump(),
        result=result,
    )
    return result


def recommend(d: Demand):
    return recommend_with_source(d, source="recommend")


def stress():
    cases = []
    for i, title in enumerate(
        "带饭 取快递 借充电宝 打印资料 代领教材 送雨伞 借实验服 自习位提醒 代买药品 晚间搬行李".split()
    ):
        d = Demand(
            category=title,
            dropoff_building=list(ZONES)[i % 6],
            reward_points=4 + i % 5,
            time_slot=[
                "12:00-12:30",
                "17:30-18:00",
                "11:30-12:00",
                "15:30-16:00",
                "19:00-19:30",
                "18:00-18:30",
                "10:30-11:00",
                "12:30-13:00",
                "16:00-16:30",
                "20:00-21:00",
            ][i],
        )
        result = recommend_with_source(d, source="stress_test")
        cases.append(
            dict(**d.model_dump(), **result, round_count=len(result["rounds"]))
        )
    return dict(
        cases=cases,
        success_count=sum(c["success"] for c in cases),
        avg_rounds=sum(c["round_count"] for c in cases) / len(cases),
    )
