# CareerOS AI — Evaluation Methodology & Results

## Methodology

CareerOS AI evaluates both **retrieval quality** and **agentic LLM reliability** across a labelled benchmark dataset (`backend/app/evaluation/test_cases.json`, 8 evaluation cases evaluated against the 30 synthetic sample jobs in `data/sample_jobs.csv`).

### Metrics Implemented
- **Precision@K**: Fraction of top-K retrieved jobs that appear in the labelled relevant set.
- **Recall@K**: Fraction of all labelled relevant jobs retrieved within the top-K results.
- **Mean Average Precision (MAP)**: Mean of average precision across all retrieval-labelled queries.
- **NDCG@K**: Normalized Discounted Cumulative Gain evaluating ranking position quality.
- **Structured Output Validity Rate**: Fraction of agent runs producing schema-valid `StructuredAgentOutput` JSON.
- **Tool Execution Success Rate**: Fraction of agent runs where all Pydantic-validated backend tool calls succeeded.
- **Groundedness Rate**: Fraction of runs where all cited job IDs exist in retrieved DB contexts (and out-of-domain queries trigger zero fabricated listings).
- **Average Latency (ms)**: End-to-end retrieval + LangGraph agent execution latency.

## Measured Baseline Results (`baseline-hybrid-v1`, K=5)

Measured via `POST /api/v1/evaluation/run` on live FastAPI (`uvicorn`) with `LLM_PROVIDER=mock` and `EMBEDDING_PROVIDER=tfidf-fallback` (`deterministic-semantic-hash-384`):

| Metric | Measured Value |
| --- | --- |
| Precision@5 | **0.6286** (62.9%) |
| Recall@5 | **0.8357** (83.6%) |
| Mean Average Precision (MAP) | **0.7869** (78.7%) |
| NDCG@5 | **0.8295** (83.0%) |
| Structured Output Validity Rate | **1.0000** (100%) |
| Tool Execution Success Rate | **1.0000** (100%) |
| Groundedness Rate | **1.0000** (100%) |
| Average Latency | **217.45 ms** |

> **Scope Note**: The benchmark above measures deterministic local mode (`mock` LLM + 384-d deterministic semantic hashing) against the 30 synthetic sample job records. When `LLM_PROVIDER=gemini` (or `openai`) and `EMBEDDING_PROVIDER=sentence-transformers` (`all-MiniLM-L6-v2`) are enabled with API credentials, re-run `POST /api/v1/evaluation/run` to compare live model configurations directly in the Evaluation Dashboard.
