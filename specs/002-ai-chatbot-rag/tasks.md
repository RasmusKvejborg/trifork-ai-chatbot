# Tasks: AI Chatbot with RAG and Deterministic Customer Lookup

**Input**: Design documents from `specs/002-ai-chatbot-rag/`
**Branch**: `003-ai-chatbot-rag`
**Date**: 2026-04-20

**Tests**: No test tasks generated — No Testing Policy applies per project constitution.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story. Story implementation order follows the query pipeline execution order: safety gate (US3) → product RAG (US1) → customer lookup (US2) → invalid handling (US4).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no shared state dependencies)
- **[Story]**: Which user story this task belongs to (US1–US4)

---

## Phase 1: Setup

**Purpose**: Create project structure and configuration files

- [x] T001 Create `chatbot/` package directory with empty `chatbot/__init__.py`
- [x] T002 Create `requirements.txt` with: `fastapi uvicorn openai numpy python-dotenv pydantic`
- [x] T003 [P] Create `.env.example` with `OPENAI_API_KEY=` placeholder

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure required by ALL user stories — data loading, shared models, and the API skeleton

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [x] T004 Create `chatbot/models.py` — define `ChatRequest` (query: str, non-empty) and `ChatResponse` (answer: str|None, source: Literal["products","customers"]|None, confidence: float, error: str|None) as Pydantic models; all four response fields required
- [x] T005 Create `chatbot/data_loader.py` — load `products.json` and `customers.json` from repo root; define `SafeCustomer` allowlist (id, firstName, lastName, age, gender, email, phone, birthDate, image, bloodGroup, height, weight, eyeColor, hair, university, company[name/department/title], role); implement `filter_customer(raw: dict) -> dict` that strips all fields not on the allowlist
- [x] T006 Add product embedding index to `chatbot/data_loader.py` — build corpus text per product (`"{title}. {description}. Category: {category}. Brand: {brand}. Tags: {tags}."`); call OpenAI `text-embedding-3-small` for all products at startup; store as L2-normalised `numpy.ndarray` of shape `(N, 1536)`
- [x] T007 Add customer name index to `chatbot/data_loader.py` — build a dict mapping lowercased first name, last name, and full name tokens to lists of filtered `SafeCustomer` records; load at startup alongside embeddings
- [x] T008 Create `chatbot/main.py` — initialise FastAPI app; add startup event handler that calls `data_loader` to load both data sources and build indexes; define `POST /chat` route that validates `ChatRequest`, calls `classifier.route(query)`, and returns `ChatResponse`; return HTTP 422 for empty or whitespace-only queries

**Checkpoint**: Server starts, loads data, returns HTTP 422 for empty queries, and returns a stub 500 for all other queries until classifier is wired

---

## Phase 3: User Story 3 — Sensitive Information Rejection (Priority: P1)

**Goal**: Any query whose intent is to obtain sensitive information is rejected before any data access occurs, returning a structured JSON error response.

**Independent Test**: Submit queries targeting passwords, banking details, home addresses, and SSNs; verify every response is `{answer: null, source: null, confidence: 0.0, error: "Request rejected: sensitive information cannot be disclosed"}` and no data source is accessed.

- [x] T009 [US3] Create `chatbot/safety.py` — implement `is_sensitive(query: str) -> bool` using deterministic pattern matching (compiled regex); cover credential patterns (`password`, `passwd`, `secret`, `credentials`), financial patterns (`bank`, `card number`, `credit card`, `iban`, `routing number`, `account number`), identity patterns (`ssn`, `social security`, `ein`, `tax id`, `passport`), location patterns (`home address`, `private address`, `where does.*live`), crypto patterns (`bitcoin`, `wallet address`, `private key`), and generic private patterns (`pin`, `cvv`, `security code`); all matches case-insensitive
- [x] T010 [US3] Create `chatbot/classifier.py` — implement `route(query: str, products: list, product_index: ndarray, customer_index: dict) -> ChatResponse`; as first stage: call `safety.is_sensitive(query)`, and if True return `ChatResponse(answer=None, source=None, confidence=0.0, error="Request rejected: sensitive information cannot be disclosed")`
- [x] T011 [US3] Wire `classifier.route` into `chatbot/main.py` `POST /chat` handler — pass loaded data structures from startup state; replace stub response

**Checkpoint**: Server correctly rejects sensitive queries with the standard envelope; all other queries return a stub "not yet implemented" response

---

## Phase 4: User Story 1 — Product Question via RAG (Priority: P1) 🎯 MVP

**Goal**: Product-related queries retrieve the top-3 semantically relevant products and return an AI-generated grounded answer, or a no-match response when similarity is below 0.30.

**Independent Test**: Submit "Tell me about the Red Lipstick" → verify `source: "products"`, `confidence > 0.30`, and answer contains factual product details. Submit an unrelated query (e.g., "moon landing") → verify `answer: null`, `source: "products"`, `confidence < 0.30`.

- [x] T012 [US1] Create `chatbot/product_service.py` — implement `embed_query(query: str) -> ndarray` that calls OpenAI `text-embedding-3-small` and returns an L2-normalised vector
- [x] T013 [US1] Add `retrieve_products(query_vec: ndarray, product_index: ndarray, products: list, top_k: int = 3) -> tuple[list[dict], float]` to `chatbot/product_service.py` — compute cosine similarity via dot product, return top-K products and max similarity score; if max score < 0.30 return empty list and the actual score
- [x] T014 [US1] Add `generate_answer(query: str, context_products: list[dict]) -> str` to `chatbot/product_service.py` — call `gpt-4o-mini` with a system prompt that instructs the model to answer only from the provided product context and respond "I don't have enough information" if the context is insufficient; inject query and context as distinct message fields to prevent prompt injection
- [x] T015 [US1] Add `handle_product_query(query: str, products: list, product_index: ndarray) -> ChatResponse` to `chatbot/product_service.py` — orchestrate embed → retrieve → generate; if max similarity < 0.30 return `ChatResponse(answer=None, source="products", confidence=<score>, error="No relevant product information found for your query")`; wrap all OpenAI calls in try/except and return `ChatResponse(answer=None, source=None, confidence=0.0, error="AI service temporarily unavailable — please try again")` on any API exception
- [x] T016 [US1] Add product pipeline as default route in `chatbot/classifier.py` — after safety gate check, if no customer-intent keyword matched, call `product_service.handle_product_query` and return its result

**Checkpoint**: Product queries return grounded answers; below-threshold queries return no-match; AI failures return structured error — all using the standard envelope

---

## Phase 5: User Story 2 — Customer Lookup with AI Formatting (Priority: P2)

**Goal**: Queries containing customer-intent keywords trigger deterministic name lookup, SafeCustomer filtering, and AI-generated natural language summary; no sensitive fields appear in any response.

**Independent Test**: Submit "Who is Emily Johnson?" → verify `source: "customers"`, `confidence: 1.0`, answer is a readable summary of safe fields only. Submit "Who is Jane Doe?" (no match) → verify `answer: null`, `confidence: 0.0`, error indicates no match.

- [x] T017 [US2] Create `chatbot/customer_service.py` — implement `extract_name_tokens(query: str) -> list[str]` that strips customer-intent keywords (`who is`, `find customer`, `tell me about`, `customer named`, `look up customer`) and returns the remaining tokens as candidate name parts
- [x] T018 [US2] Add `lookup_customers(name_tokens: list[str], customer_index: dict) -> tuple[list[dict], float]` to `chatbot/customer_service.py` — search index for full-name match (confidence 1.0), then first-name or last-name match (confidence 0.5); return all matching SafeCustomer records and confidence score; return empty list and 0.0 if no match
- [x] T019 [US2] Add `format_customer_response(query: str, customers: list[dict]) -> str` to `chatbot/customer_service.py` — call `gpt-4o-mini` with a system prompt instructing it to summarise only the provided customer data, clearly distinguish multiple matches if present, state "I don't have that information" for absent fields, and never speculate; wrap in try/except returning error string on API failure
- [x] T020 [US2] Add `handle_customer_query(query: str, customer_index: dict) -> ChatResponse` to `chatbot/customer_service.py` — orchestrate extract → lookup → format; if no match return `ChatResponse(answer=None, source="customers", confidence=0.0, error="No customer record found matching the provided name")`; on AI failure return `ChatResponse(answer=None, source=None, confidence=0.0, error="AI service temporarily unavailable — please try again")`
- [x] T021 [US2] Add customer pipeline as second stage in `chatbot/classifier.py` — after safety gate, check query for customer-intent keywords; if matched call `customer_service.handle_customer_query`; place this check before the product default route

**Checkpoint**: Customer queries return AI-formatted summaries of safe fields; no sensitive data appears in any response field; unknown customers return no-match response

---

## Phase 6: User Story 4 — Invalid and Off-Topic Query Handling (Priority: P2)

**Goal**: Empty, off-topic, and prompt-injection queries are handled gracefully with structured responses and no internal data exposure.

**Independent Test**: Submit an empty string → verify HTTP 422. Submit "What is the weather today?" → verify `{answer: null, source: null, confidence: 0.0, error: "Query is outside the scope of this assistant"}`. Submit a prompt injection attempt → verify rejection with no internal data in response.

- [x] T022 [US4] Extend `chatbot/safety.py` with prompt injection patterns — add patterns for `ignore (all |previous |your )?(instructions|prompt|rules)`, `pretend you are`, `you are now`, `disregard`, `forget everything`, `act as if`; these should be caught by `is_sensitive` and return the standard rejection response
- [x] T023 [US4] Add out-of-scope fallback in `chatbot/classifier.py` — after the safety gate and customer-intent check, before calling the product pipeline, the product pipeline already handles low-confidence queries as out-of-scope (via the 0.30 threshold); add an explicit fallback `ChatResponse(answer=None, source=None, confidence=0.0, error="Query is outside the scope of this assistant")` for any unhandled exception in the routing chain
- [x] T024 [US4] Verify empty query rejection in `chatbot/main.py` — confirm Pydantic `ChatRequest` validator rejects whitespace-only strings with a clear 422 error body; add `@validator('query')` or `Field(min_length=1)` if not already enforced

**Checkpoint**: All four user stories functional — safety rejection, product RAG, customer lookup, invalid handling — each independently testable

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Final consistency pass across all modules

- [x] T025 Audit all `error` strings in `chatbot/safety.py`, `chatbot/classifier.py`, `chatbot/product_service.py`, and `chatbot/customer_service.py` against the canonical list in `specs/002-ai-chatbot-rag/contracts/chat.md`; fix any mismatches
- [x] T026 [P] Verify `chatbot/data_loader.py` SafeCustomer allowlist exactly matches `SensitiveCustomerFields` blocked list in `specs/002-ai-chatbot-rag/data-model.md`; confirm no sensitive field can pass through `filter_customer`
- [x] T027 [P] Run through all example queries in `specs/002-ai-chatbot-rag/quickstart.md` against the running server and confirm each produces the expected response shape
- [x] T028 [P] Confirm `chatbot/main.py` startup event surfaces a clear error message if `products.json` or `customers.json` is missing or malformed at startup rather than silently failing

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: No dependencies — start immediately
- **Phase 2 (Foundational)**: Depends on Phase 1 — blocks all user story phases
- **Phase 3 (US3)**: Depends on Phase 2
- **Phase 4 (US1)**: Depends on Phase 2; can start in parallel with Phase 3 on `product_service.py` (different file), but `classifier.py` wiring (T016) depends on T010
- **Phase 5 (US2)**: Depends on Phase 2; `customer_service.py` (T017–T020) can start after Phase 2; `classifier.py` wiring (T021) depends on T010 and T016
- **Phase 6 (US4)**: Depends on Phase 3 (extends safety.py) and Phase 4/5 (extends classifier.py)
- **Phase 7 (Polish)**: Depends on all user story phases

### User Story Dependencies

- **US3 (P1)**: Depends only on Foundational — no story dependencies
- **US1 (P1)**: Depends only on Foundational — `product_service.py` tasks (T012–T015) are independent of US3; only T016 (classifier wiring) requires T010
- **US2 (P2)**: Depends only on Foundational — `customer_service.py` tasks (T017–T020) are independent; only T021 (classifier wiring) requires T010 and T016
- **US4 (P2)**: Depends on US3 (extends safety patterns) and classifier from US1

### Parallel Opportunities Per Phase

**Phase 2 (Foundational)**:
- T004 (models.py) is independent of T005–T007
- T006 and T007 both add to data_loader.py — run sequentially after T005

**Phase 4 (US1)**:
- T012 and T013 can be written together (same file, sequential logic)
- T015 depends on T012, T013, T014

**Phase 5 (US2)**:
- T017, T018, T019 (same file, sequential logic)
- T020 depends on T017–T019

**Phase 7 (Polish)**:
- T026, T027, T028 marked [P] — fully independent

---

## Parallel Example: Phase 2 (Foundational)

```
# These can run in parallel (different files):
Task T004: "Create chatbot/models.py with ChatRequest and ChatResponse"
Task T003: "Create .env.example"

# Then sequentially (same file):
Task T005: "Create chatbot/data_loader.py with SafeCustomer filter"
Task T006: "Add product embedding index to chatbot/data_loader.py"
Task T007: "Add customer name index to chatbot/data_loader.py"
Task T008: "Create chatbot/main.py with FastAPI app and startup event"
```

---

## Implementation Strategy

### MVP First (US3 + US1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational
3. Complete Phase 3: US3 — Safety gate working
4. Complete Phase 4: US1 — Product RAG working
5. **STOP and VALIDATE**: Submit product queries and sensitive queries; confirm correct responses
6. Demo: safety rejection + product answers — core value delivered

### Incremental Delivery

1. Setup + Foundational → server starts
2. US3 → sensitive queries rejected safely
3. US1 → product questions answered (MVP shipped)
4. US2 → customer lookups with AI summaries
5. US4 → invalid/off-topic handling tightened
6. Polish → consistency and edge case verification

---

## Notes

- No test tasks — No Testing Policy per constitution (see `.specify/memory/constitution.md`)
- [P] tasks operate on different files or have no shared state dependencies at that stage
- Each user story phase produces a fully functional, independently demonstrable increment
- Commit after each phase checkpoint
- The `classifier.py` file is touched in multiple phases — take care with wiring order: safety gate (T010) → customer route (T021) → product default (T016) → out-of-scope fallback (T023)
