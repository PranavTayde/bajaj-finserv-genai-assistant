# Architecture Notes

## Request boundaries

### Loan request
`User -> signed session -> orchestrator -> LoanService -> exact fields -> optional LLM wording`

The LLM never receives the CSV or a customer ID that it can choose.

### Fund request
`User -> orchestrator -> RAG -> top-k page-aware chunks -> LLM -> answer + sources`

### Cross-sell request
`User -> orchestrator -> CrossSellEngine -> approved decision -> LLM wording`

## Threat model

- Prompt injection: treat retrieved/user text as untrusted content; system instructions are higher priority and the model has no database tools.
- Broken object-level authorization: derive customer identity from the signed session, never from the user question.
- Secret leakage: secrets remain in backend environment variables.
- Sensitive logs: do not log raw customer records or prompts in production.
- Model failure: deterministic account paths can still return exact data; other paths fail closed.
- Data leakage through RAG: only the factsheet is indexed; customer data is never embedded into the document store.

## Production improvements

- OIDC/OAuth2 + MFA instead of demo passcode.
- Postgres/managed relational DB with row-level authorization patterns.
- Managed vector database with tenant/document ACLs.
- Redis response/retrieval caching.
- Model gateway with budgets, retries, timeouts and circuit breakers.
- OpenTelemetry traces and Prometheus/Grafana metrics.
- PII redaction before logs/traces.
- Human/advisor handoff for regulated investment interactions.
- Automated RAG evaluation set for factuality, retrieval recall and refusal behavior.
- Load tests before claiming concurrency targets.
