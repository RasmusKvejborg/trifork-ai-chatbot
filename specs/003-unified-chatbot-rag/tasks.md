# Tasks: AI Chatbot — Unified Retrieval with Single LLM Call

**Input**: Design documents from `specs/003-unified-chatbot-rag/`
**Branch**: `003-unified-chatbot-rag`
**Date**: 2026-04-20

**Tests**: No test tasks generated — No Testing Policy applies per project constitution.

**Context**: The system retrieves both product and customer data and uses a single LLM call to generate a response.

**Unchanged files** (do not touch): `chatbot/__init__.py`, `chatbot/data_loader.py`, `chatbot/safety.py`, `chatbot/main.py`

**Organization**: Tasks ordered by dependency. product_service and customer_service trimming (US1, US2) can run in parallel. classifier.py rewrite (US3) depends on both completing first.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no shared state dependencies)
- **[Story]**: Which user story this task belongs to (US1–US4)

---

## Phase 1: Setup

**Purpose**: Confirm working baseline before refactoring

- [x] T001 Confirm existing `chatbot/` package runs — ensure `products.json`, `customers.json`, and `.env` (with `OPENAI_API_KEY`) are present at repo root; verify `uvicorn chatbot.main:app` starts without error

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Update the shared response model — blocks all user story phases

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [x] T002 Update `chatbot/models.py` — remove `source` field from `ChatResponse` entirely; the model MUST contain exactly three fields: `answer: str | None`, `confidence: float`, `error: str | None`; remove `"both"` and the entire `source` Literal from the import and class definition

**Checkpoint**: `ChatResponse` has exactly three fields. Any reference to `source` in the codebase is now a broken import — proceed to user story phases to fix them.

---

## Phase 3: User Story 1 — Product RAG Retrieval Service (Priority: P1) 🎯 MVP

**Goal**: `chatbot/product_service.py` exposes only retrieval functions (no LLM coupling). The module provides `embed_query()` and `retrieve_products()` for use by the unified classifier.

**Independent Test**: Import `product_service`; call `embed_query` and `retrieve_products` against the loaded product index; verify the module has no reference to `ChatResponse`, `gpt-4o-mini`, or any chat completion call.

- [x] T003 [US1] Trim `chatbot/product_service.py` — delete `_CHAT_MODEL`, `_SYSTEM_PROMPT`, `generate_answer()`, and `handle_product_query()`; keep `_SIMILARITY_THRESHOLD = 0.30`, `_EMBEDDING_MODEL = "text-embedding-3-small"`, `embed_query(query, client) -> np.ndarray`, and `retrieve_products(query_vec, product_index, products, top_k=3) -> tuple[list[dict], float]`; remove the `from .models import ChatResponse` import

**Checkpoint**: `product_service.py` contains only two functions and two constants. No `ChatResponse`, no LLM call.

---

## Phase 4: User Story 2 — Customer Lookup Retrieval Service (Priority: P1)

**Goal**: `chatbot/customer_service.py` exposes only retrieval functions (no LLM coupling). The module provides `extract_name_tokens()` and `lookup_customers()` for use by the unified classifier.

**Independent Test**: Import `customer_service`; call `extract_name_tokens("Who is Emily Johnson?")` and verify tokens include `["emily", "johnson"]`; call `lookup_customers` against the loaded customer index; verify no reference to `ChatResponse` or chat completion call.

- [x] T004 [US2] Trim `chatbot/customer_service.py` — keep ONLY simple tokenization and lookup:
  - Remove `_INTENT_STRIP`, `_NOISE_WORDS`, and any regex-based filtering
  - Implement `extract_name_tokens(query)` as a simple split:
      tokens = [t.strip("?!.,").lower() for t in query.split() if t.strip("?!.,")]
  - Keep `lookup_customers()` deterministic (match on first name, last name, full name)
  - Delete `_CHAT_MODEL`, `_SYSTEM_PROMPT`, `format_customer_response()`, and `handle_customer_query()`
  - Remove any `ChatResponse` imports

**Checkpoint**: `customer_service.py` contains only two functions and one compiled regex. No `ChatResponse`, no LLM call.

---

## Phase 5: User Story 3 — Unified Classifier with Single LLM Call (Priority: P2)

**Goal**: `chatbot/classifier.py` implements the complete unified pipeline: safety gate → both retrievals → single LLM call → `ChatResponse`. This phase also finalises US1, US2, and US4 (safety gate) by wiring all retrieval functions into one coherent flow.

**Independent Test**: Start the server and submit: (a) a product query → `answer` non-null, `confidence > 0.30`; (b) a customer query ("Who is Emily Johnson?") → `answer` non-null, `confidence` 1.0; (c) a sensitive query → `answer: null`, `error: "Request rejected: sensitive information cannot be disclosed"`; (d) an off-topic query → `answer: null`, `error: "No relevant information found for your query"`.

- [x] T005 [US3] Rewrite `chatbot/classifier.py` — full implementation described below:

  **Remove**: `_CUSTOMER_INTENT` regex constant and the `if _CUSTOMER_INTENT.search(query)` branch that routes to `customer_service.handle_customer_query`; remove the bare `except Exception` fallback that called `product_service.handle_product_query`

  **Add module-level constants**:
  ```
  _CHAT_MODEL = "gpt-4o-mini"
  _SYSTEM_PROMPT = (unified prompt — see plan.md LLM System Prompt section)
  ```

  **Add private helper `_build_llm_context(products: list[dict], customers: list[dict]) -> str`**:
  - If products non-empty: format as `"PRODUCTS:\n"` followed by one line per product: `"- {title} | {description} | Category: {category} | Brand: {brand} | Price: {price} | Tags: {tags}"`
  - If products empty: `"PRODUCTS: (no relevant products found)"`
  - If customers non-empty: format as `"CUSTOMERS:\n"` followed by each customer's key-value pairs
  - If customers empty: `"CUSTOMERS: (no matching customer records found)"`
  - Join both blocks with `"\n\n"`

  **Add private helper `_generate_response(query, products, customers, client) -> str`** (async):
  - Build context via `_build_llm_context`
  - Call `client.chat.completions.create(model=_CHAT_MODEL, messages=[{system: _SYSTEM_PROMPT}, {user: f"{context}\n\nQuestion: {query}"}], max_tokens=512, temperature=0.2)`
  - Return `response.choices[0].message.content.strip()`

  **Rewrite `route(query, client, products, product_index, customer_index) -> ChatResponse`** (async):
  1. `if safety.is_sensitive(query):` → return `ChatResponse(answer=None, confidence=0.0, error="Request rejected: sensitive information cannot be disclosed")`
  2. Inside `try/except Exception`: call `await product_service.embed_query(query, client)` then `product_service.retrieve_products(query_vec, product_index, products)` → on exception return `ChatResponse(answer=None, confidence=0.0, error="AI service temporarily unavailable — please try again")`
  3. Call `customer_service.extract_name_tokens(query)` then `customer_service.lookup_customers(name_tokens, customer_index)` (synchronous, no try/except needed)
  4. If both `matched_products` and `matched_customers` are empty: return `ChatResponse(answer=None, confidence=0.0, error="No relevant information found for your query")`
  5. Determine `confidence`: if products non-empty use `round(product_score, 4)`; if customers non-empty and products empty use `customer_confidence`; if both non-empty use `round(max(product_score, customer_confidence), 4)`
  6. Inside `try/except Exception`: call `await _generate_response(query, matched_products, matched_customers, client)` → on exception return `ChatResponse(answer=None, confidence=0.0, error="AI service temporarily unavailable — please try again")`
  7. Return `ChatResponse(answer=answer, confidence=confidence, error=None)`

**Checkpoint**: All four user story scenarios pass. Server handles product queries, customer queries, cross-domain queries, sensitive rejections, and off-topic queries — all with the three-field response envelope. Exactly one LLM call per non-rejected request.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Update spec artifacts to reflect the `source` field removal decided during clarification

- [x] T006 [P] Update `specs/003-unified-chatbot-rag/contracts/chat.md` — remove `source` field from the Response Schema table, all response JSON examples, and the Canonical Error Strings table; update the response schema comment to "three fields always present"; keep all other content unchanged
- [x] T007 [P] Update `specs/003-unified-chatbot-rag/data-model.md` — remove `source` row from the ChatResponse fields table; remove `source` from the Invariants list; update the pipeline state machine to remove the source-determination step; update the Confidence Scoring Rules table to remove source references
- [x] T008 [P] Update `specs/003-unified-chatbot-rag/quickstart.md` — remove `"source": ...` line from every expected JSON response block in the curl examples
- [x] T009 [P] Update `specs/003-unified-chatbot-rag/plan.md` — remove `source` from the Source determination table and architecture flow diagram; remove the `"both"` Literal reference from the Files Changed section for `models.py`; update the Error Strings table if it references source

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: No dependencies — verify baseline first
- **Phase 2 (Foundational)**: Depends on Phase 1 — **BLOCKS all user story phases**
- **Phase 3 (US1)**: Depends on Phase 2; independent of Phase 4
- **Phase 4 (US2)**: Depends on Phase 2; independent of Phase 3
- **Phase 5 (US3)**: Depends on **both** Phase 3 AND Phase 4 completing (classifier calls both services)
- **Phase 6 (Polish)**: Depends on Phase 5; T006–T009 are all independent of each other [P]

### User Story Dependencies

- **US1 (P1)**: Only depends on Foundational (T002)
- **US2 (P1)**: Only depends on Foundational (T002)
- **US4 (P1)**: Covered by T005 — `safety.py` is unchanged; safety gate is the first check in the new `route()` function
- **US3 (P2)**: Depends on US1 (T003) and US2 (T004) — classifier wires both retrieval services

### Parallel Opportunities

- **T003 and T004** can run in parallel — different files, no shared dependencies
- **T006, T007, T008, T009** can all run in parallel — different files, independent edits

---

## Parallel Example: Phase 3 + 4

```
# These run in parallel (different files):
T003: "Trim chatbot/product_service.py — keep embed_query() and retrieve_products() only"
T004: "Trim chatbot/customer_service.py — keep extract_name_tokens() and lookup_customers() only"

# Then sequentially (depends on T003 + T004):
T005: "Rewrite chatbot/classifier.py — unified pipeline"
```

---

## Implementation Strategy

### MVP (US1 + US2 core retrieval, then classifier)

1. Complete Phase 1: Verify baseline
2. Complete Phase 2: Update models.py (remove source)
3. Complete Phase 3 + 4 in parallel: Trim both service files
4. Complete Phase 5: Rewrite classifier.py
5. **STOP and VALIDATE**: All four user story scenarios pass
6. Complete Phase 6: Update spec artifacts

### Incremental Delivery

1. T001 → server confirmed working
2. T002 → model updated (three-field response)
3. T003 + T004 (parallel) → retrieval services cleaned up
4. T005 → unified classifier live — all stories functional
5. T006–T009 (parallel) → spec artifacts consistent with implementation

---

## Notes

- No test tasks — No Testing Policy per constitution (see `.specify/memory/constitution.md`)
- `chatbot/main.py` signature `route(query, client, products, product_index, customer_index)` is unchanged — no update needed
- `chatbot/safety.py` is unchanged — the is_sensitive() function and all regex patterns remain as-is
- `chatbot/data_loader.py` is unchanged — all loading and indexing functions remain as-is
- Phase 6 tasks update spec artifacts only, not source code — safe to skip if not needed immediately
