from datetime import datetime,timedelta
from pydantic import Field,AliasChoices
from core.state import Input, student,students,require,uid,now
from core import db

config=dict(single_limit=50,daily_limit=200)
orders={}
ledger=[]
initial={u:s['points_balance'] for u,s in students.items()}
pool=0
rehearsing=False


def save_config():
    if not rehearsing:
        db.save_escrow_config(config['single_limit'], config['daily_limit'])


def _restore():
    global pool
    cfg = db.load_escrow_config()
    if cfg and not db.is_ephemeral():
        config.update(cfg)
    else:
        db.save_escrow_config(config['single_limit'], config['daily_limit'])
    if db.is_ephemeral():
        return
    saved_orders, saved_ledger = db.load_escrow_state()
    orders.clear()
    orders.update(saved_orders)
    ledger[:] = saved_ledger
    pool = 0
    for u, s in students.items():
        s['points_balance'] = initial[u]
        s['frozen_points'] = 0
    for e in ledger:
        o = orders.get(e['order_id'])
        req_id = o['requester_id'] if o else None
        amt = e['amount']
        for account, delta in ((e['debit_account'], -amt), (e['credit_account'], amt)):
            if account == 'ESCROW':
                pool += delta
                if req_id and req_id in students:
                    students[req_id]['frozen_points'] += delta
            elif account in students:
                students[account]['points_balance'] += delta


_restore()


class Limits(Input):
    single_limit:int=Field(gt=0,le=100000)
    daily_limit:int=Field(gt=0,le=100000)


class Order(Input):
    requester_id:str
    helper_id:str
    points:int=Field(gt=0,strict=True,validation_alias=AliasChoices('points','amount','reward_points'))
    task_title:str=Field(default='校园互助',max_length=60)
    timeout_seconds:int=Field(default=900,ge=1,le=86400)


class Action(Input):
    action:str
    resolution:str=''


def transfer(o,source,target,amount,memo):
    global pool
    if amount==0:
        return
    for account,delta in ((source,-amount),(target,amount)):
        if account=='ESCROW':
            pool+=delta
            students[o['requester_id']]['frozen_points']+=delta
        else:
            students[account]['points_balance']+=delta
    entry=dict(entry_id=uid(),order_id=o['order_id'],debit_account=source,
               credit_account=target,amount=amount,memo=memo,timestamp=now())
    ledger.append(entry)
    if not rehearsing:
        db.append_escrow_ledger(entry)


def budget(u,n):
    s=student(u)
    today=now()[:10]
    spent=sum(o['points'] for o in orders.values() if o['requester_id']==u and o['created_at'][:10]==today)
    check_limits(spent,n)
    require(s['points_balance']>=n,'可用积分不足')


def check_limits(spent,n):
    require(n<=config['single_limit'],f"超出单笔上限 {config['single_limit']} 积分")
    require(spent+n<=config['daily_limit'],'超出今日累计上限')


def create(d,session_id=None):
    from core.state import clean
    student(d.helper_id)
    require(d.requester_id!=d.helper_id and clean(d.task_title),'请检查双方账号和标题')
    budget(d.requester_id,d.points)
    t=now()
    o=dict(**d.model_dump(),order_id=uid(),status='FROZEN',session_id=session_id,created_at=t,
           expires_at=(datetime.fromisoformat(t)+timedelta(seconds=d.timeout_seconds)).isoformat())
    orders[o['order_id']]=o
    if not rehearsing:
        db.save_escrow_order(o)
    transfer(o,d.requester_id,'ESCROW',d.points,'下单冻结')
    return o


def act(oid,a,res='',internal=False):
    require(oid in orders,'订单不存在',404)
    o=orders[oid]
    require(internal or not o['session_id'],'请从协商会话完成该订单')
    status=o['status']
    n=o['points']
    if status=='FROZEN' and a=='accept':
        o['status']='ACCEPTED'
    elif status=='ACCEPTED' and a=='dispute':
        o['status']='DISPUTED'
    else:
        if status=='FROZEN' and a in ('cancel','timeout_refund'):
            end='TIMEOUT_REFUNDED' if a=='timeout_refund' else 'CANCELLED_REFUNDED'
            pay=0
        elif status=='ACCEPTED' and a=='confirm_release':
            end,pay='RELEASED',n
        elif status=='DISPUTED' and a=='arbitrate':
            options={'split':n//2,'refund_requester':0,'release_helper':n}
            require(res in options,'请选择有效裁决')
            end,pay='ARBITRATED',options[res]
            o['resolution']=res
        else:
            require(False,'当前状态不允许此操作')
        transfer(o,'ESCROW',o['requester_id'],n-pay,a+' 退款')
        transfer(o,'ESCROW',o['helper_id'],pay,a+' 放款')
        o['status']=end
    if not rehearsing:
        db.save_escrow_order(o)
    return o


def expire():
    t=now()
    for o in orders.values():
        if o['status']=='FROZEN' and o['expires_at']<=t:
            act(o['order_id'],'timeout_refund')


def reconcile():
    expected=sum(o['points'] for o in orders.values() if o['status'] in ('FROZEN','ACCEPTED','DISPUTED'))
    frozen=sum(s['frozen_points'] for s in students.values())
    balances={**initial,'ESCROW':0}
    debit=credit=0
    for e in ledger:
        a,b,n=e['debit_account'],e['credit_account'],e['amount']
        if a in balances:
            balances[a]-=n
            debit+=n
        if b in balances:
            balances[b]+=n
            credit+=n
    start=sum(initial.values())
    current=sum(s['points_balance'] for s in students.values())+pool
    replay=balances['ESCROW']==pool and all(balances[u]==s['points_balance'] for u,s in students.items())
    return dict(total_debit=debit,total_credit=credit,pool_balance=pool,expected_pool=expected,
                frozen_points=frozen,initial_total_points=start,current_total_points=current,replay_ok=replay,
                balanced=debit==credit and expected==pool==frozen and start==current and replay)
