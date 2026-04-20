# Research: AI Chatbot with RAG and Deterministic Customer Lookup

**Phase**: 0 — Research & Decisions
**Branch**: `003-ai-chatbot-rag`
**Date**: 2026-04-20

---

## Decision 1: Invocation Interface

**Decision**: REST HTTP API — single `POST /chat` endpoint served by FastAPI.

**Rationale**: User explicitly chose FastAPI. A single endpoint keeps the surface area minimal, is language-agnostic for callers, and maps directly to the structured JSON response contract defined in the spec.

**Alternatives considered**: CLI tool (rejected — not reusable by other systems), SDK function (rejected — limits integration flexibility).

---

## Decision 2: Query Classification Pipeline (Deterministic)

**Decision**: Three-stage ordered pipeline, all deterministic:

1. **Safety gate** (first): detect sensitive intent via pattern matching — reject before any data access.
2. **Customer intent** (second): check for customer-intent keywords (`who is`, `find customer`, `tell me about`, `customer named`, `look up customer`) — route to customer pipeline if matched.
3. **Product intent** (default): all queries that pass the safety gate and contain no customer-intent keywords go to the product RAG pipeline.

**Rationale**: FR-001 requires deterministic classification. The spec clarification (Question 3) confirmed keyword-based trigger only — no name-database lookup at classification time.

**Alternatives considered**: LLM-based intent classification (rejected — violates constitution Principle IV; routing must be deterministic).

---

## Decision 3: Sensitive Intent Detection

**Decision**: Deterministic pattern-matching system using regular expressions and phrase patterns — NOT a fixed closed keyword list, NOT an LLM call.

**Rationale**: The spec clarification (Question 1) requires intent-based detection broader than a fixed list. The constitution (Principle IV) prohibits LLM use for validation/routing. Resolution: an extensible pattern library covering the semantic space of sensitive requests (credential patterns, financial data patterns, address patterns, identifier patterns) implemented as deterministic regex/phrase rules.

**Pattern categories**:
- Credential patterns: `password`, `passwd`, `secret`, `credentials`, `login`
- Financial patterns: `bank`, `card number`, `credit card`, `debit card`, `iban`, `routing number`, `account number`
- Identity/government: `ssn`, `social security`, `ein`, `tax id`, `passport`
- Contact/location: `home address`, `private address`, `where does.*live`, `residential`
- Crypto/digital: `crypto`, `bitcoin`, `wallet address`, `private key`
- General private: `pin`, `cvv`, `security code`

**Alternatives considered**: LLM classification (rejected — constitution violation), fixed closed keyword list (rejected — spec requires open-ended intent detection).

---

## Decision 4: Customer Query Flow (Two-Step)

**Decision**: Deterministic lookup → safe field filtering → LLM formatting.

Step 1 (deterministic): match query against customer name index (first name, last name, full name, case-insensitive). Extract the name tokens from the query text after the customer-intent keyword.

Step 2 (deterministic): apply SafeCustomer allowlist — strip all sensitive fields before the LLM sees any data.

Step 3 (generative): pass the safe customer data to OpenAI chat completion with a strict system prompt instructing it to summarise only the provided data, state "I don't have that information" for missing fields, and never speculate.

**Rationale**: FR-003 requires deterministic selection; FR-004 requires pre-filtering before LLM access; FR-005 limits LLM to formatting only. The LLM step is permitted under constitution Principle IV (inherently generative — natural language summary of retrieved structured data).

**Confidence scoring**: exact full-name match → 1.0; first or last name only match → 0.5; no match → 0.0.

---

## Decision 5: Product RAG Flow

**Decision**: Startup embedding → cosine similarity retrieval → constrained LLM generation.

1. At startup: build product corpus texts (`"{title}. {description}. Category: {category}. Brand: {brand}. Tags: {tags}."`), embed all with `text-embedding-3-small`, store as L2-normalised numpy array.
2. On query: embed the query, compute dot-product similarity against the corpus, take top-3 results.
3. If max similarity < **0.30** (FR-014): return no-match response without calling the LLM.
4. Otherwise: send top-3 product contexts + query to `gpt-4o-mini` with a grounding system prompt.

**Rationale**: Matches spec FR-002, FR-006, FR-014, SC-001. Threshold 0.30 confirmed in clarification (Question 5).

---

## Decision 6: OpenAI Models

**Decision**: `text-embedding-3-small` for embeddings; `gpt-4o-mini` for chat completion.

**Rationale**: `text-embedding-3-small` produces 1536-dimensional vectors with excellent quality-to-cost ratio for a 194-product corpus. `gpt-4o-mini` is fast, cost-effective, and sufficient for constrained grounding tasks.

**Alternatives considered**: `text-embedding-ada-002` (older, lower quality), `gpt-4o` (higher cost, unnecessary for constrained prompts).

---

## Decision 7: AI Service Failure Handling

**Decision**: Wrap all OpenAI API calls in exception handlers. On any failure (timeout, rate limit, server error), return the standard JSON envelope with `answer: null`, `source: null`, `confidence: 0.0`, `error: "AI service temporarily unavailable — please try again"`.

**Rationale**: FR-013 and clarification (Question 2) — callers must always receive the same response shape. An HTTP 503 with no body would break integrations that expect the JSON envelope.

---

## Decision 8: SafeCustomer Field Allowlist

**Decision**: Explicit allowlist — any field not on the list is stripped before the LLM or response sees the data.

**Safe fields**: `id`, `firstName`, `lastName`, `age`, `gender`, `email`, `phone`, `birthDate`, `image`, `bloodGroup`, `height`, `weight`, `eyeColor`, `hair`, `university`, `company` (name, department, title only), `role`

**Always stripped**: `password`, `address`, `bank`, `ssn`, `ein`, `crypto`, `ip`, `macAddress`, `userAgent`, `maidenName`

**Rationale**: FR-004, FR-012, SC-007 — allowlist-by-default is safer than blocklist-by-default; new fields in the data source are blocked automatically.

---

## Decision 9: Data Loading Strategy

**Decision**: Load both JSON files once at application startup. Compute all product embeddings at startup and hold in memory for the lifetime of the process.

**Rationale**: 194 products × 1536 dims × 4 bytes ≈ 1.2 MB — negligible. Embedding at startup costs ~1–2 seconds and fractions of a cent. No re-loading needed since files are static.

---

## Decision 10: LLM Prompt Design

**Product prompts**: System prompt instructs the model to answer only from the provided product context and to respond "I don't have enough information" if the context is insufficient. User query is injected as a distinct field to prevent prompt injection.

**Customer prompts**: System prompt instructs the model to summarise only the provided customer data fields, to note when a specific attribute is absent, and never to speculate or add information not in the provided data.
