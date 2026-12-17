"""Measure actual API calls through ASGI, excluding network transport."""
import os,tempfile,time,csv,statistics,logging
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
with tempfile.TemporaryDirectory() as tmp:
    os.environ['NOQS_DB']=str(Path(tmp)/'bench.db')
    import server
    from fastapi.testclient import TestClient
    logging.disable(logging.CRITICAL)
    client=TestClient(server.app)
    rows=[]
    for mode in ('database_miss','memory_hit'):
        client.get('/api/menu')
        for i in range(200):
            if mode=='database_miss':
                with server.lock: server.cache.clear()
            start=time.perf_counter_ns(); r=client.get('/api/menu'); elapsed=(time.perf_counter_ns()-start)/1e6
            assert r.status_code==200 and r.headers['X-Cache']==('MISS' if mode=='database_miss' else 'HIT')
            rows.append((mode,i+1,elapsed,float(r.headers['X-Elapsed-Ms'])))
    # Separate microbenchmark isolates lookup from HTTP overhead.
    for mode in ('database_lookup','memory_lookup'):
        server.get_menu()
        for i in range(200):
            start=time.perf_counter_ns()
            if mode=='database_lookup': server.read_db()
            else:
                with server.lock:
                    assert time.monotonic_ns()<server.cache[server.KEY][0]
                    payload=server.cache[server.KEY][1]
            rows.append((mode,i+1,(time.perf_counter_ns()-start)/1e6,None))
    out=Path(__file__).parent
    with (out/'performance_metrics.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['scenario','sample','elapsed_ms','server_elapsed_ms']);w.writerows(rows)
    lines=['# Performance reporting summary','','Measured locally using SQLite and process-local memory; 200 sequential samples per scenario. API measurements use FastAPI TestClient (ASGI, no network). No artificial database delay. Lookup measurements isolate database access versus locked memory access.','','| Scenario | Mean (ms) | Median (ms) | P95 (ms) |','|---|---:|---:|---:|']
    means={}
    for mode in dict.fromkeys(r[0] for r in rows):
        v=sorted(r[2] for r in rows if r[0]==mode); means[mode]=statistics.mean(v)
        lines.append(f'| {mode} | {means[mode]:.6f} | {statistics.median(v):.6f} | {v[189]:.6f} |')
    lines += ['',f'Lookup speed ratio (database / memory): {means["database_lookup"]/means["memory_lookup"]:.2f}x.',f'API mean latency reduction: {(1-means["memory_hit"]/means["database_miss"])*100:.2f}%. Negative values indicate no observed improvement.', '', 'The database path opens a connection and executes SQL; the hit path avoids both. API overhead can dominate for a tiny local database. These results are not production capacity estimates. For multiple workers or hosts, use shared Redis and distributed invalidation/locking; this implementation intentionally uses one worker.']
    (out/'performance_report.md').write_text('\n'.join(lines),encoding='utf-8')
