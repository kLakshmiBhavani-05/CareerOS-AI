# Accuracy Evaluation

## Evaluation Conditions

- 30 synthetic jobs.
- 8 evaluation queries.
- Seven queries have labeled relevant jobs; one is an insufficient-context query.
- Mock LLM mode.
- SQLite used for all newly measured comparisons.
- No real hiring or candidate dataset.

## Baseline versus Real Sentence Transformer

| Metric | Hash fallback baseline | Real MiniLM, weighted hybrid |
|---|---:|---:|
| Precision@5 | 0.6286 | 0.6857 |
| Recall@5 | 0.8357 | 0.8929 |
| MAP | 0.7869 | 0.8103 |
| NDCG@5 | 0.8295 | 0.8810 |

The real model improved every measured aggregate metric on this synthetic dataset. This is not a real-world accuracy claim.

## Weighted versus Reciprocal Rank Fusion

Both methods used the real MiniLM embeddings and the identical labeled dataset.

| Metric | Weighted 60/40 | RRF |
|---|---:|---:|
| P@5 | 0.6857 | 0.6571 |
| P@10 | 0.3429 | 0.3571 |
| R@5 | 0.8929 | 0.8643 |
| R@10 | 0.8929 | 0.9286 |
| NDCG@5 | 0.8810 | 0.8485 |
| NDCG@10 | 0.8810 | 0.8856 |
| MRR | 1.0000 | 0.9286 |
| MAP | 0.8103 | 0.8139 |

RRF improved P@10, R@10, NDCG@10, and MAP on this dataset. The existing weighted hybrid remains the default because it performed better at P@5, R@5, NDCG@5, and MRR. RRF is exposed as an API-supported alternative.

## Agent and Grounding

- Structured validity: 1.000
- Tool execution success: 1.000
- Groundedness: 1.000
- These values used mock/deterministic behavior and are not real-provider evidence.

