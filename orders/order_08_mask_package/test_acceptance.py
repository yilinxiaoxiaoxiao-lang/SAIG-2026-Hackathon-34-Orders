"""Run offline with python test_acceptance.py. Never touch live settings."""
from datetime import datetime,timedelta
from pathlib import Path
from uuid import uuid4
from threading import Thread
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import json
import subprocess
import sys
import unittest
import app
from generate_samples import CASES,ROOT,generate

class Quiet(app.Handler):
    def log_message(self,*args): pass

class Acceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if any(not (ROOT/(k+'.gif')).exists() for k in CASES): generate()
        cls.server=app.ThreadingHTTPServer(('127.0.0.1',0),Quiet)
        Thread(target=cls.server.serve_forever,daemon=True).start()
        cls.base='http://127.0.0.1:'+str(cls.server.server_port)
        cls.original=app.CONFIG

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        app.CONFIG=cls.original

    def setUp(self):
        app.CONFIG=app.BASE/f'.test-{uuid4()}.json'
        self.addCleanup(app.CONFIG.unlink, missing_ok=True)
        self.now=datetime.now().replace(second=0,microsecond=0)

    def api(self,path,data=None,exclude=False):
        if isinstance(data,dict): data=json.dumps(data).encode()
        req=Request(self.base+'/api/'+path,data,headers={'X-Local':'1','X-Exclude':str(int(exclude))})
        with urlopen(req,timeout=12) as r:
            self.assertEqual(r.status,200)
            return json.load(r)

    def set_window(self,on=True,start=-5,end=30):
        return self.api('settings',dict(enabled=on,**{k:(self.now+timedelta(minutes=v)).isoformat(timespec='minutes')
            for k,v in [('start',start),('end',end)]}))

    def clip(self,k,skip=False):
        return self.api('analyze',(ROOT/(k+'.gif')).read_bytes(),skip)

    def test_repository_scan(self):
        term=''.join(map(chr,(0x5947,0x88c5,0x5f02,0x670d)))
        encodings=('utf8','utf-16le','utf-16be','gb18030','utf-32le','utf-32be')
        hits=[]
        for p in app.BASE.rglob('*'):
            data=p.read_bytes() if p.is_file() else b''
            if term in p.name or any(term.encode(e) in data for e in encodings):
                hits.append(str(p))
        self.assertEqual(hits,[])
        for name in ['ONE_PAGER.md','DEMO_SCRIPT_5MIN.md']:
            self.assertGreater((app.BASE/name).stat().st_size,500)
        html=(app.BASE/'index.html').read_text(encoding='utf8')
        self.assertNotIn('https://',html)
        self.assertNotIn('http://',html)

    def test_default_off(self):
        state=self.api('health')
        self.assertEqual(state['status'],'ok')
        self.assertIs(state['enabled'],False)
        self.assertIs(state['active'],False)
        self.assertFalse(self.set_window(False)['enabled'])
        self.assertEqual(self.clip('hood'),{'status':'inactive','reasons':[]})
        app.CONFIG.write_text('{')
        self.assertFalse(self.api('settings')['enabled'])

    def test_window_persistence_expiry_and_manual_off(self):
        c=self.set_window(True,5,35)
        self.assertTrue(c['enabled'])
        self.assertFalse(c['active'])
        self.assertEqual(self.clip('parcel')['reasons'],[])
        self.assertEqual(json.loads(app.CONFIG.read_text())['start'],c['start'])
        fresh=subprocess.check_output([sys.executable,'-c',
            'import app,json,sys; app.CONFIG=app.Path(sys.argv[1]); print(json.dumps(app.settings()))',
            str(app.CONFIG)],cwd=app.BASE)
        self.assertEqual(json.loads(fresh),c)
        self.assertTrue(app.settings(self.now+timedelta(minutes=5))['active'])
        self.assertFalse(app.settings(self.now+timedelta(minutes=35))['enabled'])
        self.assertFalse(self.api('settings')['enabled'])
        self.assertTrue(self.set_window()['active'])
        self.assertFalse(self.set_window(False)['active'])
        self.assertEqual(self.clip('hood')['status'],'inactive')
        for a,b in [(10,10),(30,5),(-30,-5),(0,1441)]:
            with self.assertRaises(HTTPError) as ctx: self.set_window(True,a,b)
            ctx.exception.close(); self.assertEqual(ctx.exception.code,400)
        self.assertFalse(self.api('settings')['enabled'])

    def test_positives_and_exclusion_override(self):
        self.set_window()
        for k in ['hood','shield','parcel']:
            result=self.clip(k)
            self.assertEqual(result['status'],'review',k)
            self.assertEqual(result['reasons'],['疑似携带超大件包裹' if k=='parcel' else '全脸遮挡持续停留'])
        self.assertEqual(self.clip('hood',True),dict(status='excluded',reasons=[]))

    def test_exclusions_and_boundaries(self):
        self.set_window()
        excluded=['robe','costume','hat','medical','both']
        cases=[self.clip(k) for k in excluded]
        rate=sum(bool(c['reasons']) for c in cases)/len(cases)
        print('Synthetic exclusions FPR:',format(rate,'.1%'))
        self.assertLessEqual(rate,.05)
        self.assertTrue(all(c['status']=='clear' for c in cases))
        for k in ['walk','short','small','static']:
            self.assertEqual(self.clip(k)['status'],'clear',k)
        self.assertEqual(len(self.api('samples')),12)
        with self.assertRaises(HTTPError) as ctx: self.api('analyze',b'bad input')
        ctx.exception.close(); self.assertEqual(ctx.exception.code,400)

if __name__=='__main__':
    result=unittest.main(verbosity=2,exit=False).result
    if not result.wasSuccessful(): raise SystemExit(1)
    print('ALL PASS')


