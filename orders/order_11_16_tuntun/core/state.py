import json
import re
import sys
from copy import deepcopy
from datetime import datetime,timezone,timedelta
from functools import wraps
from threading import RLock
from uuid import uuid4
from fastapi import HTTPException
from pydantic import BaseModel,ConfigDict
from generate_data import DATA
from core.credit_fraud import detect, profile
from core import db

sys.path.insert(0,str(DATA.parent.parent.parent))
from shared.llm_client import chat_completion, extract_json, get_llm_config

students={s['student_id']:s for s in json.loads((DATA/'students.json').read_text('utf8'))}
history=json.loads((DATA/'orders_history.json').read_text('utf8'))
vault=tuple(v for s in students.values() for v in s['privacy_policy']['private_vault'].values())
lock=RLock()
risks=detect(history)

db.seed_credit_reviews(history)
if not db.is_ephemeral():
    _seen_ids = {r['order_id'] for r in history}
    for _row in db.load_live_credit_reviews():
        if _row['order_id'] not in _seen_ids:
            history.append(_row)
            _seen_ids.add(_row['order_id'])
    risks[:] = detect(history)
    for _u, _s in students.items():
        _s['credit_score'] = profile(_u, history, risks)['credit_score']
db.sync_fraud_alerts(risks, source="system")


class Input(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)


def atomic(fn):
    @wraps(fn)
    def wrapped(*args,**kwargs):
        with lock:
            return deepcopy(fn(*args,**kwargs))
    return wrapped


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat()


def uid():
    return uuid4().hex


def require(ok,msg='请求参数无效',code=400):
    if not ok:
        raise HTTPException(code,msg)


def student(u):
    require(u in students,'未找到虚拟账号',404)
    return students[u]


def clean(s):
    return not any(v in s for v in vault) and not re.search(
        r'\d{7}|1[3-9](?:[-\s]?\d){9}|\d+栋\s*\d+室|private_vault|手机号|学号|课表|宿舍号',s,re.I)


def enhance(enabled,prompt,system=""):
    if enabled and clean(prompt):
        try:
            result=chat_completion([{'role':'system','content':'你是校园互助助手。仅输出请求的 JSON 对象，不输出身份信息。'+system},
                                    {'role':'user','content':prompt}],timeout=8.0,max_tokens=400)
            obj=extract_json(result['content'])
            if isinstance(obj,dict) and clean(str(obj)):
                return obj
        except Exception:
            pass
    return {}


def refresh():
    risks[:]=detect(history)
    for u,s in students.items():
        s['credit_score']=profile(u,history,risks)['credit_score']
    db.sync_fraud_alerts(risks, source="system")
