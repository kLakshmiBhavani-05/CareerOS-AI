# Performance Report

## Environment

- OS: Microsoft Windows NT 10.0.26300.0
- CPU: Intel 13th Gen i7-13620H
- RAM: 16,397,608 KB reported by Windows
- Python: 3.10
- Database: SQLite for measured benchmarks
- Job catalogue: 30 synthetic records
- Embedding provider: real MiniLM or deterministic hash fallback

## Measured Results

| Benchmark | Result |
|---|---:|
| Real MiniLM cold load + first embedding | 384 dimensions, 8.906 seconds |
| Backend test suite | 13 passed in 15.54 seconds |
| Frontend build | 1.18 seconds, 1,594 modules |
| Hash fallback evaluation average latency | 160.57 ms |
| Real MiniLM weighted evaluation average latency | 207.09 ms |

The first embedding latency includes model loading; subsequent embedding calls are faster through singleton caching.

## Search Comparison

The 30-record real-MiniLM weighted retrieval:

- P@5 0.6857
- R@5 0.8929
- NDCG@5 0.8810
- MRR 1.0000

The RRF alternative:

- P@10 0.3571
- R@10 0.9286
- NDCG@10 0.8856
- MAP 0.8139

## Not Measured

- PostgreSQL native query latency.
- 100-, 1,000-, and 10,000-record PostgreSQL benchmarks.
- API and agent load/concurrency latency.
- Real-provider network latency.
- Frontend-to-backend end-to-end latency.

