# Evidence-grounded narrative assistant

An optional server-side provider uses the OpenAI Responses API (`POST https://api.openai.com/v1/responses`) with structured JSON output, a bounded snapshot and a short request timeout. Configure `AI_PROVIDER=openai`, `OPENAI_API_KEY`, and `OPENAI_MODEL` only in ignored local environment settings. The key is never returned to the browser. The implementation uses no browser key or tool access. It validates every finding's `evidence_ids` against supplied evidence IDs and rejects malformed outputs. The provider request asks for no new citations or unsupported numeric claims.

Without credentials, deterministic readiness-based narrative is generated and stored separately with provider `deterministic`; provider status remains unavailable. No demonstration AI response exists. Model output does not calculate or alter deterministic indices. Current runs contain readiness/provenance IDs only, so the model cannot make substantive evidence findings from empty IDs.

The current implementation has not been called against an OpenAI account. The Responses endpoint and structured output direction follow [official OpenAI migration guidance](https://platform.openai.com/docs/guides/migrate-to-responses).
