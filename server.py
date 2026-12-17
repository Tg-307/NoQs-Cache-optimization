"""NoQs menu API: cache-aside, TTL, invalidation and precision profiling."""
import os, json, time, sqlite3, logging, threading
from pathlib import Path
from contextlib import closing
from decimal import Decimal
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s')
log = logging.getLogger('noqs')
DB = Path(os.getenv('NOQS_DB', str(Path(__file__).with_name('menu.db'))))
TTL = int(os.getenv('CACHE_TTL_SECONDS', '30'))
if TTL <= 0: raise ValueError('TTL must be positive')
KEY = 'noqs:menu:v1'
lock = threading.RLock()
cache = {}
app = FastAPI(title='NoQs Cache Optimization')

def metric(stage, start, **extra):
    elapsed = (time.perf_counter_ns()-start)/1_000_000
    log.info(json.dumps({'stage':stage,'elapsed_ms':round(elapsed,6),**extra}))
    return elapsed

def connect():
    return sqlite3.connect(DB, timeout=10)

def init_db():
    with closing(connect()) as c, c:
        c.execute('CREATE TABLE IF NOT EXISTS menu (id INTEGER PRIMARY KEY, name TEXT NOT NULL, price_paise INTEGER NOT NULL)')
        c.executemany('INSERT OR IGNORE INTO menu VALUES (?, ?, ?)', [(1,'Masala Dosa',8000),(2,'Coffee',4500),(3,'Paneer Sandwich',12000)])
init_db()

class MenuUpdate(BaseModel):
    id: int = Field(gt=0)
    name: str = Field(min_length=1,max_length=120)
    price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)

def read_db():
    start=time.perf_counter_ns()
    try:
        with closing(connect()) as c, c:
            rows=c.execute('SELECT id,name,price_paise FROM menu ORDER BY id').fetchall()
        return [{'id':i,'name':n,'price':p/100} for i,n,p in rows]
    finally: metric('database_read',start)

def get_menu():
    # One lock prevents concurrent miss stampedes and stale refill after PUT.
    start=time.perf_counter_ns()
    with lock:
        metric('lock_wait',start)
        start=time.perf_counter_ns()
        entry=cache.get(KEY)
        if entry and time.monotonic_ns() < entry[0]:
            payload=entry[1]
            metric('cache_lookup',start,result='HIT')
            return payload,'HIT'
        cache.pop(KEY,None)
        metric('cache_lookup',start,result='MISS')
        payload=read_db()
        start=time.perf_counter_ns()
        cache[KEY]=(time.monotonic_ns()+TTL*1_000_000_000,payload)
        metric('cache_fill',start,ttl_seconds=TTL)
        return payload,'MISS'

@app.middleware('http')
async def profile(request: Request, call_next):
    start=time.perf_counter_ns()
    status=500
    try:
        response=await call_next(request)
        status=response.status_code
        response.headers['X-Elapsed-Ms']=f'{(time.perf_counter_ns()-start)/1e6:.6f}'
        return response
    finally: metric('request_to_response',start,method=request.method,path=request.url.path,status=status)

@app.get('/api/menu')
def menu():
    from fastapi.responses import JSONResponse
    data,result=get_menu()
    return JSONResponse(data,headers={'X-Cache':result,'Cache-Control':'no-store'})

@app.put('/api/menu')
def update(item: MenuUpdate):
    start=time.perf_counter_ns()
    with lock:
        metric('lock_wait',start)
        start=time.perf_counter_ns()
        with closing(connect()) as c, c:
            cursor=c.execute('UPDATE menu SET name=?,price_paise=? WHERE id=?',(item.name,int(item.price*100),item.id))
            if cursor.rowcount==0: raise HTTPException(404,'Menu item not found')
        metric('database_write_commit',start)
        start=time.perf_counter_ns()
        cache.pop(KEY,None)
        metric('cache_invalidation',start)
    return {'message':'Menu updated; cache invalidated','id':item.id}
