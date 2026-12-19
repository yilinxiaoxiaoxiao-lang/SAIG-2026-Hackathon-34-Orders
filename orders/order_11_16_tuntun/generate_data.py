import json
import random
from datetime import datetime,timedelta
from pathlib import Path
from core.credit_fraud import detect,profile

DATA=Path(__file__).resolve().parent/'data'
ZONES=dict(zip('枫园3栋 樱园5栋 桂园2栋 梅园1栋 湖滨4栋 信息学部6栋'.split(),
               [(0,0),(180,90),(360,0),(30,380),(540,240),(760,420)]))
STYLES='软萌社恐 热心话痨 严谨学霸'.split()
PUBLIC='nickname building idle_slots personality'.split()
SECRET='phone dorm_room class_schedule student_no'.split()
ACTIONS='spend_points meetup share_location'.split()


def sid(i):
    return f'STU_{i:03}'


def generate():
    rng=random.Random(8011)
    rows=[]
    def add(a,b,t,seed=False):
        state='COMPLETED' if seed else rng.choices(['COMPLETED','CANCELLED','DISPUTED'],[88,9,3])[0]
        title,cat=rng.choice([('带热干面','带饭'),('取纸箱','快递'),('打印讲义','学习'),('送伞','生活')])
        rows.append(dict(order_id=f'H{len(rows)+1:04}',requester_id=sid(a),helper_id=sid(b),
            task_title=title,category=cat,points=2 if seed else rng.randint(2,15),status=state,
            created_at=(t-timedelta(minutes=1 if seed else 18)).isoformat(),completed_at=t.isoformat(),
            requester_rating=5 if seed else rng.choice([3,4,5,5]),helper_rating=5 if seed else rng.choice([4,5]),
            requester_comment='按时收到啦' if state=='COMPLETED' else '未交付',
            helper_comment='交接很顺利' if state=='COMPLETED' else '交接中止',is_synthetic_fraud_seed=seed))
    for i in range(208):
        add(*rng.sample(range(1,21),2),datetime(2026,3,1,8)+timedelta(hours=4*i))
    for i in range(12):
        add(21+i%2,22-i%2,datetime(2026,5,1,12)+timedelta(days=i),True)
        add(24+i%3,24+(i+1)%3,datetime(2026,6,1,12)+timedelta(days=i),True)
    for i in range(8):
        add(23+i%2,24-i%2,datetime(2026,5,21,10)+timedelta(minutes=i*2),True)
    risks=detect(rows)
    students=[]
    for i,name in enumerate('团子 拿铁 极客 星冰 桃酥 糯米 布丁 云朵 青柠 海盐 蛋挞 小麦 可可 泡芙 瓜子 柚子 棉花 松饼 章鱼 抹茶 板栗 冰沙 山竹 风铃 月牙 汽水'.split(),1):
        z=list(ZONES)[(i-1)%6]
        vault=dict(phone=f'199-0000-{100+i:04}',dorm_room=f'{i}栋{400+i}室',
                   class_schedule=f'周三上午虚拟高数{i}班/周四实验{i}组',student_no=f'2027{i:04}')
        students.append(dict(student_id=sid(i),nickname=z[:2]+name+'仔',tuntun_name=name+'豚',
            building=z,zone_coords=ZONES[z],personality=STYLES[(i-1+i//6)%3],
            idle_slots=[rng.choice(['10:30-13:30','11:30-13:00','08:00-14:00']),rng.choice(['14:00-19:30','17:30-22:30','15:00-21:30'])],
            willingness_score=rng.randint(55,98)/100,points_balance=rng.randint(150,300),frozen_points=0,
            credit_score=profile(sid(i),rows,risks)['credit_score'],
            privacy_policy=dict(public_fields=PUBLIC,forbidden_fields=SECRET,require_confirm_actions=ACTIONS,private_vault=vault),
            anti_harassment=dict(blocked_ids=[],rate_limit_per_min=5,sensitive_topics='转账 借钱 兼职刷单 约出去喝酒 发私密照 线下私聊'.split())))
    DATA.mkdir(exist_ok=True)
    for name,items in [('students',students),('orders_history',rows)]:
        (DATA/(name+'.json')).write_text(json.dumps(items,ensure_ascii=False,indent=2),encoding='utf8')
        print(name,len(items))

if __name__=='__main__':
    generate()
