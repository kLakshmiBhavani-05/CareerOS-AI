"""Information retrieval evaluation metrics: Precision@K, Recall@K, MAP, and NDCG@K."""

from __future__ import annotations

import math
from typing import Iterable, List, Sequence, Set


def precision_at_k(retrieved_ids: Sequence[str], relevant_ids: Set[str], k: int) -> float:
    if k <= 0:
        return 0.0
    top_k = list(retrieved_ids)[:k]
    if not top_k:
        return 0.0
    hits = sum(1 for doc_id in top_k if doc_id in relevant_ids)
    return hits / float(len(top_k))


def recall_at_k(retrieved_ids: Sequence[str], relevant_ids: Set[str], k: int) -> float:
    if not relevant_ids or k <= 0:
        return 0.0
    top_k = list(retrieved_ids)[:k]
    hits = sum(1 for doc_id in top_k if doc_id in relevant_ids)
    return hits / float(len(relevant_ids))


def average_precision(retrieved_ids: Sequence[str], relevant_ids: Set[str]) -> float:
    if not relevant_ids:
        return 0.0
    hits = 0
    sum_prec = 0.0
    for idx, doc_id in enumerate(retrieved_ids, start=1):
        if doc_id in relevant_ids:
            hits += 1
            sum_prec += hits / float(idx)
    return sum_prec / float(len(relevant_ids))


def ndcg_at_k(retrieved_ids: Sequence[str], relevant_ids: Set[str], k: int) -> float:
    if not relevant_ids or k <= 0:
        return 0.0
    top_k = list(retrieved_ids)[:k]
    dcg = 0.0
    for idx, doc_id in enumerate(top_k, start=1):
        rel = 1.0 if doc_id in relevant_ids else 0.0
        if rel > 0.0:
            dcg += rel / math.log2(idx + 1)

    ideal_hits = min(len(relevant_ids), k)
    idcg = sum(1.0 / math.log2(idx + 1) for idx in range(1, ideal_hits + 1))
    return dcg / idcg if idcg > 0.0 else 0.0


def reciprocal_rank(retrieved_ids: Sequence[str], relevant_ids: Set[str]) -> float:
    if not relevant_ids:
        return 0.0
    for rank, doc_id in enumerate(retrieved_ids, start=1):
        if doc_id in relevant_ids:
            return 1.0 / float(rank)
    return 0.0


def evaluate_retrieval_batch(
    results_per_query: Iterable[tuple[List[str], Set[str]]],
    k: int = 5,
) -> dict:
    precisions: List[float] = []
    recalls: List[float] = []
    aps: List[float] = []
    ndcgs: List[float] = []

    for retrieved, relevant in results_per_query:
        if not relevant:
            continue
        precisions.append(precision_at_k(retrieved, relevant, k))
        recalls.append(recall_at_k(retrieved, relevant, k))
        aps.append(average_precision(retrieved, relevant))
        ndcgs.append(ndcg_at_k(retrieved, relevant, k))

    count = len(precisions)
    if count == 0:
        return {
            "queries_evaluated": 0,
            "precision_at_k": 0.0,
            "recall_at_k": 0.0,
            "mean_average_precision": 0.0,
            "ndcg_at_k": 0.0,
        }

    return {
        "queries_evaluated": count,
        "precision_at_k": round(sum(precisions) / count, 4),
        "recall_at_k": round(sum(recalls) / count, 4),
        "mean_average_precision": round(sum(aps) / count, 4),
        "ndcg_at_k": round(sum(ndcgs) / count, 4),
    }
