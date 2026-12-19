from collections import defaultdict
from datetime import datetime,timedelta,timezone
from statistics import mean


def detect(rows):
    pairs, users, edges = (defaultdict(list) for _ in range(3))
    risks = []

    def flag(kind, people, orders, score, evidence):
        risks.append(dict(type=kind, student_ids=sorted(people), risk_score=score,
                          order_ids=[o['order_id'] for o in orders], evidence=evidence))

    for o in rows:
        if o['status'] != 'COMPLETED':
            continue
        a, b = o['requester_id'], o['helper_id']
        pairs[tuple(sorted((a,b)))].append(o)
        for u in (a,b):
            users[u].append(o)
        edges[a,b].append(o)
    for pair, group in pairs.items():
        avg = mean((o['requester_rating']+o['helper_rating'])/2 for o in group)
        if len(group)>=5 and avg>=4.8:
            flag('PAIR_REPEAT',pair,group,85,f'{len(group)} 次重复互助，双向均分 {avg:.2f}')
    def completion_time(order):
        t=datetime.fromisoformat(order['completed_at'])
        return t if t.tzinfo else t.replace(tzinfo=timezone(timedelta(hours=8)))

    seen=set()
    for u, group in users.items():
        group.sort(key=completion_time)
        times=list(map(completion_time,group))
        left=0
        best=[]
        for i,t in enumerate(times):
            while (t-times[left]).total_seconds()>1800:
                left+=1
            if i-left+1>len(best):
                best=group[left:i+1]
        key=frozenset(o['order_id'] for o in best)
        if len(best)>=4 and key not in seen:
            seen.add(key)
            people={o[k] for o in best for k in ('requester_id','helper_id')}
            flag('SHORT_WINDOW_BURST',people,best,92,f'{u} 在30分钟内完成 {len(best)} 单')
    graph=defaultdict(set)
    for (a,b),group in edges.items():
        if len(group)>=3:
            graph[a].add(b)

    def walk(path):
        for v in sorted(graph.get(path[-1],())):
            if v==path[0] and len(path)>=3:
                ring=path+[v]
                groups=[edges[x,y] for x,y in zip(path,ring[1:])]
                flag('CLIQUE_CYCLE',path,sum(groups,[]),98,' → '.join(ring)+f'，至少 {min(map(len,groups))} 轮')
            elif v>path[0] and v not in path and len(path)<4:
                walk(path+[v])
    for u in graph:
        walk([u])
    return risks


def profile(u,rows,risks):
    accepted=[o for o in rows if o['helper_id']==u]
    n=len(accepted)
    done=sum(o['status']=='COMPLETED' for o in accepted)
    disputes=sum(o['status']=='DISPUTED' for o in accepted)
    ratings=[o['requester_rating' if o['helper_id']==u else 'helper_rating']
             for o in rows if o['status']=='COMPLETED' and u in (o['helper_id'],o['requester_id'])]
    avg=mean(ratings) if ratings else 4.5
    rate=done/n if n else 1.0
    penalty=10*len({r['type'] for r in risks if u in r['student_ids']})
    parts=dict(base=40, fulfillment=rate*30, rating=avg/5*25, volume=min(done,20)*.5,
               disputes=-8*disputes, fraud=-penalty)
    return dict(student_id=u,total_accepted_orders=n,completed_orders=done,dispute_count=disputes,
                fulfillment_rate=rate,avg_rating=avg,fraud_penalty=penalty,breakdown=parts,
                credit_score=round(max(0,min(100,sum(parts.values()))),2))
