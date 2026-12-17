# Performance reporting summary

Measured locally using SQLite and process-local memory; 200 sequential samples per scenario. API measurements use FastAPI TestClient (ASGI, no network). No artificial database delay. Lookup measurements isolate database access versus locked memory access.

| Scenario | Mean (ms) | Median (ms) | P95 (ms) |
|---|---:|---:|---:|
| database_miss | 4.333750 | 3.738150 | 7.162200 |
| memory_hit | 2.987705 | 2.764950 | 4.589300 |
| database_lookup | 0.177241 | 0.168600 | 0.208100 |
| memory_lookup | 0.000419 | 0.000400 | 0.000500 |

Lookup speed ratio (database / memory): 423.01x.
API mean latency reduction: 31.06%. Negative values indicate no observed improvement.

The database path opens a connection and executes SQL; the hit path avoids both. API overhead can dominate for a tiny local database. These results are not production capacity estimates. For multiple workers or hosts, use shared Redis and distributed invalidation/locking; this implementation intentionally uses one worker.