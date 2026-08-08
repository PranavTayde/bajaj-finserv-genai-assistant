# Bajaj Assist — Controlled GenAI Financial Assistant

A small, interview-defensible prototype for the Bajaj Finserv/Bajaj AMC GenAI assessment.

## Product idea

**Controlled GenAI, not an LLM wrapper.**

- Loan/account answers use authenticated customer-scoped backend tools.
- Mutual-fund answers use RAG over the supplied **Bajaj AMC July 2026 Factsheet** only.
- Cross-selling is deterministic and auditable; the LLM only communicates the approved result.
- Voice reuses the same assistant pipeline through browser speech recognition/synthesis.
- The UI exposes actual token usage and latency when the LLM API returns usage data.

The assessment asks for a working chat UI, customer loan questions, mutual-fund grounding, a cross-sell decision, voice interaction, and visibility into token usage/latency. It also explicitly evaluates grounding, cross-sell logic, production thinking, Python quality, security and observability.

## Architecture

```text
React UI
  |
  | Bearer session
  v
FastAPI
  |
  +--> Session/Auth gate --> signed customer session
  |
  +--> Orchestrator
  |      |
  |      +--> Loan intent --> controlled LoanService --> CSV-backed data
  |      |
  |      +--> Fund intent --> hybrid RAG --> factsheet chunks --> LLM
  |      |
  |      +--> Recommendation --> CrossSellEngine --> approved product --> LLM
  |
  +--> Telemetry --> tokens / retrieval latency / LLM latency / total latency
```

### Production target (documented, not claimed for this prototype)

```text
Load Balancer
  -> Stateless FastAPI replicas
  -> Redis/cache
  -> Primary database + read replicas
  -> Managed vector database
  -> AI/model gateway
  -> async workers for ingestion/voice jobs
  -> centralized logs, metrics and tracing
```

For 10,000 concurrent users, the important controls are horizontal scaling, stateless APIs, DB indexing/connection pooling, cache, rate limiting, LLM concurrency limits, queues, retries, circuit breakers, p95/p99 monitoring and token/cost budgets. The prototype itself does **not** claim to support 10,000 concurrent users.

## Data sources

1. `backend/app/data/customer_data.csv` — supplied customer/loan data.
2. `backend/app/data/factsheet.pdf` — supplied July 2026 Bajaj AMC factsheet.

No internet source is used by the RAG pipeline.

## RAG design

The 65-page PDF is never sent wholesale to the LLM.

```text
PDF
 -> pypdf page extraction
 -> page-preserving chunks
 -> local TF-IDF retrieval
 -> optional OpenAI embedding retrieval
 -> hybrid score
 -> source-aware page boost for named funds
 -> top-k chunks
 -> grounded LLM answer
```

The first run creates `backend/app/data/rag_cache/chunks.json`. If `OPENAI_API_KEY` is configured, embeddings are cached after first creation. Without an API key, the prototype still supports deterministic lexical retrieval so the UI can be tested; with the API key, the normal path is hybrid semantic + lexical retrieval.

Each result exposes source page metadata. For example, the Small Cap Fund's detailed factsheet is page 23. The factsheet states its investment objective is long-term capital appreciation through equity/equity-related securities of small-cap companies, and lists a base expense ratio of 1.74% Regular and 0.52% Direct. See the supplied factsheet page 23.

## Loan logic

The CSV contains 10,000 loan rows and 8,132 distinct mobile numbers. The backend never sends the raw CSV to the LLM.

The current implementation exposes controlled values such as:

- EMI
- outstanding principal
- loan amount
- repayment status
- remaining EMIs
- loan details

### Explicit data assumptions

These are assumptions about the supplied synthetic data, not claims about a real Bajaj production schema:

1. `Principal_amount` is treated as **outstanding principal** because closed loans have zero in that field while active loans have positive values.
2. Remaining EMIs are calculated as `tenure - elapsed months` using the supplied disbursement date and an as-of date of **30 June 2026**. This is not a payment-schedule calculation.
3. `Loan_amount - outstanding principal` is labeled an **estimated amount repaid** for active loans; the CSV does not provide a payment ledger.
4. A blank `DPD_30` / `DPD_90` is treated as no recorded event in this dataset. It is not interpreted as a guarantee of perfect repayment history.

## Cross-sell engine

The engine deliberately does **not** make an investment-suitability decision.

Current campaign rule:

- active loan exists
- no DPD-30/DPD-90 values on active loan(s)
- `App_score >= 8.0`

Scoring:

- 40 points: no DPD-30/DPD-90 history on active loans
- 40 points: App score >= 8.0
- 20 points: active loan relationship

If eligible, the prototype selects **Bajaj Finserv Small Cap Fund** as the campaign product. This product choice is a business-rule prototype, not financial advice. The user-facing UI explicitly labels it as a campaign eligibility signal.

This separation is intentional:

> **I separated business decisions from generative decisions.**

The LLM cannot change eligibility, score, reasons or the recommended product.

## AI vs non-AI

| Component | AI/Non-AI | Technology | Why | Token impact | Latency impact |
|---|---|---|---|---|---|
| LLM response generation | AI | Configurable OpenAI model | Natural-language generation | Main request cost | Main remote latency |
| RAG embeddings | AI | Configurable OpenAI embedding model | Semantic retrieval | Embedding calls during indexing/query | Retrieval latency |
| Voice STT | AI/platform | Browser Speech Recognition | Simple reliable voice input | No LLM tokens | Browser/network dependent |
| Voice TTS | AI/platform | Browser Speech Synthesis | Simple reliable voice output | No LLM tokens | Browser dependent |
| Authentication | Non-AI | Signed HMAC session | Customer isolation | 0 | Local |
| Authorization | Non-AI | Backend session verification | Prevent cross-customer access | 0 | Local |
| Customer data access | Non-AI | LoanService | Exact values | 0 | Local |
| Loan calculations | Non-AI | Python | Deterministic | 0 | Local |
| Cross-sell eligibility | Non-AI | CrossSellEngine | Auditable business rule | 0 | Local |
| Product selection | Non-AI | CrossSellEngine | Prevent LLM business decisions | 0 | Local |

## Token and latency observability

The developer panel displays actual values returned by the API where available:

- model
- input tokens
- output tokens
- total tokens
- retrieval latency
- LLM latency
- total latency
- retrieved chunks
- source/page

No token count or latency is fabricated. If the API is not configured, the UI shows a deterministic fallback instead.

Token controls:

- page-aware top-k retrieval
- small chunks
- concise prompts
- no raw CSV in prompts
- no full PDF in prompts
- no unnecessary second LLM call
- bounded customer data
- configurable model
- embedding cache

## Security

Prototype controls:

- signed backend session token
- customer identity comes from the backend session, not the LLM
- no API key in React
- input length validation
- no arbitrary SQL/database tool exposed to the model
- minimal telemetry content
- LLM receives only the relevant customer tool result or RAG chunks
- production should replace the demo passcode with the organization's identity provider, MFA and proper secrets management

The demo login is intentionally labeled **prototype auth only**.

## Failure handling

- LLM unavailable: deterministic loan/cross-sell fallback; extractive factsheet fallback.
- No relevant RAG chunk: `I couldn't find that information in the provided factsheet.`
- Invalid session: HTTP 401.
- Unknown customer: HTTP 404.
- Invalid input: Pydantic validation.
- Voice unsupported: UI informs the user without affecting text chat.

## Run locally

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Add OPENAI_API_KEY to .env
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open the Vite URL shown in the terminal.

Demo session defaults:

- mobile: `6148099618`
- passcode: `demo123`

Change both before any real deployment.

## 3–5 minute demo

1. **Loan:** `What is my outstanding balance?`
2. **Loan:** `How many EMIs do I have left?`
3. **RAG:** `What is the objective of the Small Cap Fund?`
4. **RAG:** `What is the expense ratio of the Small Cap Fund?`
5. **Cross-sell:** `Can you recommend something for me?`
6. Ask a fund fact that is not present; demonstrate the grounded refusal.
7. Show the engineering panel and explain actual token/latency values.
8. Click the microphone and repeat a question to demonstrate voice reuse of the same pipeline.

## Interview defense

**What exactly did you use AI for?**

AI is used for natural-language response generation, factsheet semantic retrieval through embeddings, and voice processing. Customer data access, authorization, calculations and business decisions remain deterministic.

**Why not use an LLM for everything?**

Financial account values and business eligibility need determinism, auditability and access control. An LLM is useful for language, not for authorization or financial state.

**Why RAG?**

The factsheet is the source of truth and can change. RAG lets the application retrieve only the relevant pages instead of putting all 65 pages into every prompt.

**How do you prevent hallucinations?**

The fund system retrieves relevant chunks, passes only those chunks to the generation prompt, instructs the model to use only that context, exposes source pages, and returns a fixed not-found response when retrieval is insufficient.

**How does cross-selling work?**

Customer rows go through deterministic campaign rules. The engine returns eligibility, score, reasons and product. The LLM receives the approved result and can only communicate it.

**How do you prevent one customer seeing another customer's data?**

The session token contains the customer identity. Every customer endpoint derives the mobile number from the verified backend token; the request body cannot choose a different customer ID.

**What breaks at 10,000 concurrent users?**

The main bottlenecks are LLM concurrency/latency, database connections, vector retrieval, and cost. I would scale stateless FastAPI instances horizontally, add Redis, use indexed DB access/read replicas, a managed vector store, an AI gateway, queues, rate limits, circuit breakers and p95/p99 monitoring.

**What makes this different from a normal chatbot?**

It has a hard boundary between generative and deterministic work: controlled account tools, grounded RAG, auditable cross-sell rules, customer-scoped authorization, and real telemetry.

## Limitations

- Demo authentication is not production authentication.
- The supplied CSV is treated as a static data source.
- Remaining EMI calculation is based on tenure/disbursement date, not a payment ledger.
- Browser voice support varies by browser/device.
- The prototype does not claim 10,000-concurrent-user capacity.
- Fund answers are constrained to the supplied factsheet and do not use internet sources.
