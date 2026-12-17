import os,tempfile,time,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from fastapi.testclient import TestClient
_tmp=tempfile.TemporaryDirectory()
os.environ['NOQS_DB']=str(Path(_tmp.name)/'test.db')
os.environ['CACHE_TTL_SECONDS']='1'
import server
class CacheTests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(server.app)
        with server.lock: server.cache.clear()
    def test_hit_miss_ttl(self):
        a=self.client.get('/api/menu'); self.assertEqual(a.headers['X-Cache'],'MISS')
        b=self.client.get('/api/menu'); self.assertEqual(b.headers['X-Cache'],'HIT'); self.assertEqual(a.json(),b.json())
        time.sleep(1.05); self.assertEqual(self.client.get('/api/menu').headers['X-Cache'],'MISS')
    def test_update(self):
        self.client.get('/api/menu')
        self.assertEqual(self.client.put('/api/menu',json={'id':1,'name':'Dosa','price':99.50}).status_code,200)
        r=self.client.get('/api/menu'); self.assertEqual(r.headers['X-Cache'],'MISS'); self.assertEqual(r.json()[0]['price'],99.5)
    def test_invalid_update(self):
        self.client.get('/api/menu')
        self.assertEqual(self.client.put('/api/menu',json={'id':999,'name':'Missing','price':1}).status_code,404)
        self.assertEqual(self.client.get('/api/menu').headers['X-Cache'],'HIT')
        self.assertEqual(self.client.put('/api/menu',json={'id':1,'name':'Dosa','price':-1}).status_code,422)
    def test_concurrent_reads(self):
        with ThreadPoolExecutor(max_workers=12) as pool:
            results=list(pool.map(lambda _:self.client.get('/api/menu').headers['X-Cache'],range(40)))
        self.assertEqual(results.count('MISS'),1)
if __name__=='__main__': unittest.main()
