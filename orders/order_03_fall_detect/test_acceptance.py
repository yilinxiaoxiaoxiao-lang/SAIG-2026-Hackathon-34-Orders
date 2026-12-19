
import time

import app


def run():
    costs, delays, misses, false = [], [], [], []
    cases=app.catalog()
    assert len(cases)==36 and len(set(c["id"] for c in cases))==36
    positives=0
    for case in cases:
        det=app.Detector()
        alerts=[]
        for i in range(case["frames"]):
            raw=app.sample(case["id"],i)
            start=time.perf_counter()
            frame=app.decode(raw)
            result=det.step(frame,i/case["fps"])
            costs.append((time.perf_counter()-start)*1000)
            if result["alert"]:
                assert result["duration"]>10
                alerts.append(i)
        if case["fall_frame"] is not None:
            positives+=1
            if not alerts:
                misses.append(case["id"])
            else:
                assert len(alerts)==1
                delays.append((alerts[0]-case["fall_frame"])/case["fps"])
        elif alerts:
            false.append(case["id"])
    recall=1-len(misses)/positives
    fpr=len(false)/(len(cases)-positives)
    print(f"Synthetic recall {recall:.1%}, false positive rate {fpr:.1%}, misses {misses}, false {false}")
    print(f"{len(costs)} frames, decode + inference max {max(costs):.2f} ms, mean {sum(costs)/len(costs):.2f} ms, delays {delays}")
    assert positives==6 and recall>=.9 and fpr<=.05 and max(delays)<=15 and max(costs)<200
    empty,low=[app.decode(app.sample("0-0",i)) for i in (0,12)]
    det=app.Detector(2)
    for i,frame in enumerate([empty,low,low,empty,low,low,low,low,low]):
        result=det.step(frame,i)
        assert result["alert"]==(i==7)
        if i==7:
            trigger=result
    assert not det.step(low,12)["fired"]
    original=app.DB
    try:
        app.DB=app.ROOT/("test-"+app.uuid.uuid4().hex+".db")
        db=app.connect()
        eid=app.record(db,trigger,low,dict(camera="东门",source="合成",det=det),7)
        data=dict(id=eid,reviewer="值班员",decision="排除风险",note="测试")
        app.review(db,data)
        try:
            app.review(db,data)
            raise AssertionError("duplicate review")
        except ValueError:
            pass
        db.close()
        db=app.connect()
        row=db.execute("SELECT * FROM events").fetchone()
        assert row["created"] and row["camera"]=="东门" and row["reviewed"] and row["reviewer"]=="值班员"
        assert row["note"]=="测试" and row["decision"]=="排除风险" and app.decode(row["shot"]).size
        db.close()
    finally:
        app.DB.unlink(missing_ok=True)
    app.DB=original
    print("PASS threshold, interruption, deduplication, snapshot and persistent review")


if __name__=="__main__":
    run()

