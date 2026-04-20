# Implementation Plan: AI Chatbot — Unified Retrieval with Single LLM Call

**Branch**: `003-unified-chatbot-rag` | **Date**: 2026-04-20 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/003-unified-chatbot-rag/spec.md`

## Summary

Refactor the existing chatbot (002) to replace the keyword-routing two-LLM-call pipeline with a unified architecture: for every non-rejected query, retrieve from both the product index (RAG) and the customer index (name matching), then pass both contexts to a single LLM call. The LLM selects the relevant context and generates the response. No intent classification. No per-source LLM calls.

Key simplifications agreed during planning:
- `source` field removed from `ChatResponse` (three fields only: `answer`, `confidence`, `error`)
- Customer name extraction uses plain whitespace tokenization — no noise word regex

## Technical Context

**Language/Version**: Python 3.11+
**Primary Dependencies**: FastAPI, uvicorn, openai, numpy, python-dotenv, pydantic
**Storage**: In-memory — numpy array for product embeddings (N × 1536), dict index for customer name lookup; no database
**Testing**: N/A — No Testing Policy per constitution
**Target Platform**: Local development server (uvicorn); Linux-compatible
**Project Type**: Web service (REST API, POST /chat)
**Performance Goals**: Single-user internal tool; response time governed by OpenAI API latency
**Constraints**: No external infrastructure; all data loaded at startup from `products.json` and `customers.json`
**Scale/Scope**: ~194 products, ~208 customers; single concurrent user

## Constitution Check

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Clean & Readable Code | PASS | Net code reduction; one unified flow replaces branching pipelines |
| II. Simple Architecture & Minimal Dependencies | PASS | Fewer modules with LLM code; no new dependencies; simpler tokenization than before |
| III. Separation of Concerns | PASS | product_service / customer_service = retrieval only; classifier = orchestration + LLM |
| IV. Deterministic Backend Logic | PASS | All routing and data selection is deterministic; LLM used only for response generation |
| V. Consistent API Responses | PASS | Three-field envelope always returned; source field removed entirely |

## Project Structure

### Documentation (this feature)

```text
specs/003-unified-chatbot-rag/
├── plan.md              ← this file
├── spec.md              ← feature specification (source dropped in clarification)
├── research.md          ← 5 architecture decisions
├── data-model.md        ← entities + pipeline (needs source removal update)
├── quickstart.md        ← example curl responses (needs source removal update)
├── contracts/
│   └── chat.md          ← POST /chat contract (needs source removal update)
├── checklists/
│   └── requirements.md
└── tasks.md             ← implementation task list
```

### Source Code (repository root)

```text
chatbot/
├── __init__.py           ← UNCHANGED
├── models.py             ← MODIFY: remove source field → three-field ChatResponse
├── data_loader.py        ← UNCHANGED
├── safety.py             ← UNCHANGED
├── product_service.py    ← TRIM: keep embed_query() + retrieve_products() only
├── customer_service.py   ← TRIM: plain tokenization + lookup_customers() only
├── classifier.py         ← REWRITE: unified pipeline + single LLM call
└── main.py               ← UNCHANGED

products.json             ← UNCHANGED
customers.json            ← UNCHANGED
requirements.txt          ← UNCHANGED
.env.example              ← UNCHANGED
```

## Architecture: New Request Flow

```
POST /chat { query }
  │
  ▼ [FastAPI — main.py, unchanged]
  │
  ▼ [classifier.route(query, client, products, product_index, customer_index)]
  │
  ├─ safety.is_sensitive(query) ──FAIL──→ ChatResponse(answer=null, confidence=0.0,
  │                                        error="Request rejected: sensitive information
  │                                               cannot be disclosed")
  │  PASS
  ├─ await product_service.embed_query(query, client)    ← text-embedding-3-small
  ├─ product_service.retrieve_products(vec, index, ...)  ← cosine sim, threshold 0.30
  │    → matched_products: list[dict], product_score: float
  │
  ├─ customer_service.extract_name_tokens(query)  ← plain split + strip punctuation
  ├─ customer_service.lookup_customers(tokens, index)  ← dict O(1) lookup
  │    → matched_customers: list[dict], customer_confidence: float
  │
  ├─ both empty ──→ ChatResponse(answer=null, confidence=0.0,
  │                               error="No relevant information found for your query")
  │
  │  at least one non-empty
  ├─ confidence = product_score if products; customer_confidence if customers only;
  │               max(product_score, customer_confidence) if both
  │
  ▼ [single OpenAI gpt-4o-mini call]
       system: unified prompt (use PRODUCTS for product Qs, CUSTOMERS for customer Qs,
               both if cross-domain, say "don't know" rather than guessing)
       user: "PRODUCTS: ...\n\nCUSTOMERS: ...\n\nQuestion: {query}"
  │
  └─ ChatResponse(answer=..., confidence=..., error=null)
```

## Files: Detailed Changes

### `chatbot/models.py` (modify — 1 line removed)

Remove `source` field entirely. Final model:
```python
class ChatResponse(BaseModel):
    answer: str | None
    confidence: float
    error: str | None
```
Remove `Literal` from the import if no longer used elsewhere.

### `chatbot/product_service.py` (trim)

**Keep**: `_SIMILARITY_THRESHOLD = 0.30`, `_EMBEDDING_MODEL = "text-embedding-3-small"`, `embed_query()`, `retrieve_products()`

**Delete**: `_CHAT_MODEL`, `_SYSTEM_PROMPT`, `generate_answer()`, `handle_product_query()`, `from .models import ChatResponse`

### `chatbot/customer_service.py` (trim + simplify)

**Keep**: `lookup_customers()` — unchanged logic (full-name match = 1.0, partial token match = 0.5)

**Replace tokenization**: Remove any regex-based noise-word stripping. Implement `extract_name_tokens()` as plain split:
```python
def extract_name_tokens(query: str) -> list[str]:
    return [t.strip("?!.,").lower() for t in query.split() if t.strip("?!.,")]
```

**Delete**: any regex constants (`_INTENT_STRIP`, `_NOISE_WORDS`), `_CHAT_MODEL`, `_SYSTEM_PROMPT`, `format_customer_response()`, `handle_customer_query()`, `from .models import ChatResponse`

**Confidence note**: With plain tokenization, "Who is Emily Johnson?" produces tokens `["who", "is", "emily", "johnson"]`. The full-name join `"who is emily johnson"` won't match the index. Tokens `"emily"` and `"johnson"` match individually → confidence 0.5. For bare name queries like "Emily Johnson" → full-name join matches → confidence 1.0. This is acceptable: the LLM receives the correct customer data either way.

### `chatbot/classifier.py` (rewrite)

**Remove**: `_CUSTOMER_INTENT` regex, keyword-routing `if` branch, `customer_service.handle_customer_query` call, `product_service.handle_product_query` call

**Add**:
- `_CHAT_MODEL = "gpt-4o-mini"`
- `_SYSTEM_PROMPT` — instructs LLM to use PRODUCTS for product questions, CUSTOMERS for customer questions, both for cross-domain, and state "don't know" rather than inventing
- `_build_llm_context(products, customers) -> str` — formats PRODUCTS and CUSTOMERS blocks; shows "(no relevant X found)" when list is empty
- `_generate_response(query, products, customers, client) -> str` (async) — single chat completion call
- Rewritten `route()` — full pipeline as shown in architecture diagram above

### `chatbot/main.py` (unchanged)

`route()` signature `(query, client, products, product_index, customer_index)` is identical. No changes needed.

## LLM System Prompt

```
You are an internal assistant for support and sales staff.

You have access to two data sources retrieved for this query:
- PRODUCTS: Items from the product catalogue (may be empty)
- CUSTOMERS: Customer records matching names in the query (may be empty)

Rules:
- Answer only from the provided data. Never invent or speculate.
- If the question is about a customer, use the CUSTOMERS section.
- If the question is about a product, use the PRODUCTS section.
- If the question involves both, use both sections.
- If neither section contains enough information, say so clearly.
```

## Canonical Error Strings

| String | Scenario |
|--------|----------|
| `"Request rejected: sensitive information cannot be disclosed"` | Safety gate triggered |
| `"No relevant information found for your query"` | Both retrievals returned empty |
| `"AI service temporarily unavailable — please try again"` | OpenAI API exception |
