# NoQs — Server Performance and Cache Optimization

## Setup (Windows PowerShell)
Extract the ZIP, open the extracted noqs_cache_optimization folder in VS Code, and run:

```powershell
python -m pip install -r requirements.txt
python -m uvicorn server:app --host 127.0.0.1 --port 8000
```
Run from the folder containing server.py. Use one worker. Open http://127.0.0.1:8000/docs for interactive API testing.

## Demonstration
1. Execute GET /api/menu in Swagger UI. The response header X-Cache is MISS on a cold cache.
2. Execute GET again within 30 seconds. X-Cache is HIT.
3. Execute PUT /api/menu with `{"id":1,"name":"Masala Dosa","price":95.00}`.
4. Execute GET again: MISS, with updated price. Next GET: HIT.
5. Wait 31 seconds and execute GET: MISS due to TTL.
6. Observe terminal JSON logs for cache_lookup, database_read, cache_fill, database_write_commit, cache_invalidation, lock_wait and request_to_response. X-Elapsed-Ms exposes server processing latency up to response creation, excluding network transmission.

## Tests and performance
In a second terminal, run `python -m unittest test_server` and `python benchmark.py`. Both use temporary databases. Benchmark regenerates performance_metrics.csv and performance_report.md. The bundled files contain actual measured results from the development environment.

## Design
Cache-aside: GET -> cache lookup -> HIT returns memory payload; MISS queries SQLite and stores the result with a strict 30-second monotonic-clock deadline. Expired entries are never served and are removed on access. PUT commits the relational update before invalidating the cache. A shared lock serializes refill and writes to prevent stale repopulation and cache stampedes. Prices are stored as integer paise. The cache contains at most one menu payload. Set CACHE_TTL_SECONDS before starting to change TTL. The database is initialized automatically with sample menu data.

## Scope and limitations
No existing server stack or production data was supplied, so this is a standalone demonstration with sample data. The task permits memory caching such as Redis; this solution uses Python process-local memory, not Redis. It needs a single worker for consistency. Production multi-worker or multi-host deployments require a shared cache such as Redis, merchant-specific keys, authentication, distributed coordination and realistic load testing. The supplied benchmark does not establish thousands-of-concurrent-users capacity. The concurrent test checks correctness for 40 requests with 12 threads.

## Submission artifacts
- server.py: optimized backend routing and profiling implementation
- performance_report.md: measured performance summary
- performance_metrics.csv: raw timing samples
- benchmark.py: reproducible measurement script
- test_server.py and test_results.txt: validation and execution evidence
- requirements.txt and README.md: installation and demonstration

Upload the ZIP or the two required technical artifacts separately if the official form requires separate uploads.
