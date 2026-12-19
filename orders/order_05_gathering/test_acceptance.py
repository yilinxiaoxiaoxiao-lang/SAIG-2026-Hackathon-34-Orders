import app as a
from fastapi.testclient import TestClient
from uuid import uuid4

import unittest, base64

class Acceptance(unittest.TestCase):
    def test_replay(self):
        for scene,expected in [('rush',[(6,'突增')]),('stay',[(30,'滞留')]),('queue',[]),('normal',[])]:
            cap=a.cv.VideoCapture(str(a.ROOT/'samples'/(scene+'.avi')))
            m=a.Monitor()
            got=[]
            for t in range(60):
                ok,img=cap.read()
                self.assertTrue(ok)
                pts=a.markers(img)
                if t==10:
                    self.assertEqual(len(pts),dict(rush=15,stay=11,queue=15,normal=3)[scene])
                got.extend((t,k) for k in m.step(t,pts,a.Rules(),'10:30')['events'])
            cap.release()
            self.assertEqual(got,expected,scene)

    def test_negative_hour(self):
        m=a.Monitor()
        hits=[]
        rules=a.Rules()
        for t in range(3600):
            img=a.frame('normal' if t%120<60 else 'queue',t%60)
            pts=a.markers(img)
            d=m.step(t,pts,rules,'13:00')
            self.assertEqual(d['count'],3)
            hits.extend(d['events'])
        print('Synthetic negative 3600 s, false alerts:',len(hits))
        self.assertLessEqual(len(hits),1)

    def test_rules(self):
        p=(720,245)
        self.assertTrue(a.Rules().suppress(p,'12:00'))
        for r in [a.Rules(enabled=False),a.Rules(zone=False),a.Rules(rect=(0,0,.2,.2))]:
            self.assertFalse(r.suppress(p,'12:00'))
            m=a.Monitor()
            self.assertIn('突增',[k for t in range(10) for k in m.step(t,a.markers(a.frame('queue',t)),r,'12:00')['events']])
        r=a.Rules(period=True,start='22:00',end='06:00')
        for clock,active in [('22:00',True),('05:59',True),('06:00',False),('21:59',False)]:
            self.assertEqual(r.suppress((1,2),clock),active)
        m=a.Monitor()
        for t in range(45):
            self.assertFalse(m.step(t,a.markers(a.frame('rush',t)),r,'23:00')['events'])
        self.assertEqual(m.step(45,a.markers(a.frame('rush',10)),r,'06:00')['delta'],0)

    def test_spatial_and_cooldown(self):
        m=a.Monitor()
        for t in range(100):
            pts=[(i*140,200) for i in range(6)]
            self.assertFalse(m.step(t,pts,a.Rules(zone=False),'15:00')['events'])
        m=a.Monitor()
        hits=[t for t in range(90) if '突增' in m.step(t,a.markers(a.frame('rush',t%30)),a.Rules(),'15:00')['events']]
        self.assertEqual(hits,[6,66])

    def test_http(self):
        old=a.path,a.rules
        self.addCleanup(lambda:setattr(a,'path',old[0]))
        self.addCleanup(lambda:setattr(a,'rules',old[1]))
        with TestClient(a.app,headers={'X-Local':'1'}) as c:
            a.path=a.ROOT/('test-'+uuid4().hex+'.json')
            self.addCleanup(a.path.unlink,missing_ok=True)
            self.assertEqual(c.get('/api/health').status_code,200)
            self.assertNotIn('https://',c.get('/').text)
            self.assertEqual(c.post('/api/config',json={'rect':[1,1,0,0]}).status_code,422)
            c.post('/api/config',json={'enabled':False}).raise_for_status()
            self.assertFalse(a.Rules.model_validate_json(a.path.read_bytes()).enabled)
            def fetch(t):
                return c.post('/api/frame?session=test&scene=queue&t='+str(t)).raise_for_status().json()
            d=[fetch(t) for t in range(6)][-1]
            self.assertEqual(d['events'],['突增'])
            self.assertTrue(base64.b64decode(d['image'].split(',')[1]).startswith(b'\xff\xd8'))
            c.post('/api/config',json={}).raise_for_status()
            self.assertEqual(fetch(6)['count'],3)
            jpg=a.cv.imencode('.jpg',a.np.zeros((540,960,3),a.np.uint8))[1]
            self.assertEqual(c.post('/api/frame?session=test&scene=video&t=0',content=jpg.tobytes()).json()['total'],0)

if __name__=='__main__':
    unittest.main(verbosity=2)


