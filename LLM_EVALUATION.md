# LLM Evaluation

## Mock Evaluation

The mock/deterministic suite is fully separated from real-provider evaluation.

- Structured validity: 100%.
- Tool execution success: 100%.
- Groundedness: 100%.
- Insufficient-context query: refused.
- Citations: verified against in-database UUID/external-ID records.

Mock grounding is not evidence of real LLM hallucination resistance.

## Real-Provider Evaluation

**Skipped: no Gemini or OpenAI API key was configured.**

Environment checks found neither `GEMINI_API_KEY` nor `OPENAI_API_KEY`.

No real-provider metrics are claimed.

## Provider Implementation Evidence

- Gemini/OpenAI JSON abstraction: [generator.py](/D:/CareerOS-AI/backend/app/rag/generator.py:33).
- API keys remain environment-driven through [config.py](/D:/CareerOS-AI/backend/app/config.py:27).
- Provider exceptions redact configured Gemini/OpenAI key values before logging.
- LangGraph preserves Pydantic tool argument validation and bounded 5-second tool timeout wrappers.
- Real-provider native tool-call execution was not validated against a live provider.

## Real-Provider Start Command

```powershell
$env:GEMINI_API_KEY="..."
$env:LLM_PROVIDER="gemini"
python -m pytest -v backend/tests
python -m uvicorn backend.app.main:app --reload --port 8000
```

Do not commit the key or put it in source or reports.

