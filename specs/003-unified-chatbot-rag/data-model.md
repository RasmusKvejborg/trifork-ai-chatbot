# Data Model: AI Chatbot — Unified Retrieval

**Feature**: 003-unified-chatbot-rag
**Date**: 2026-04-20

---

## Entities

### Product

Loaded from `products.json` at startup. Used for semantic similarity search (RAG).

| Field                 | Type        | Notes                                          |
|-----------------------|-------------|------------------------------------------------|
| `id`                  | int         | Unique product identifier                      |
| `title`               | str         | Product name                                   |
| `description`         | str         | Full product description                       |
| `category`            | str         | Product category                               |
| `brand`               | str \| None | Brand name; absent on some grocery items       |
| `price`               | float       | Price in USD                                   |
| `stock`               | int         | Units in stock                                 |
| `rating`              | float       | Average customer rating                        |
| `tags`                | list[str]   | Keyword tags used in corpus text               |

**RAG corpus text** (one entry per product, built at startup):
```
"{title}. {description}. Category: {category}. Brand: {brand}. Tags: {', '.join(tags)}."
```

**Product index**: L2-normalised `numpy.ndarray` of shape `(N, 1536)` where N = number of products. Built once at startup using `text-embedding-3-small` embeddings.

---

### SafeCustomer

Loaded from `customers.json` at startup. Sensitive fields are stripped at index-build time.

**Allowed fields**:

| Field        | Type           | Notes                                        |
|--------------|----------------|----------------------------------------------|
| `id`         | int            | Unique customer identifier                   |
| `firstName`  | str            | First name                                   |
| `lastName`   | str            | Last name                                    |
| `age`        | int            | Age in years                                 |
| `gender`     | str            | Gender                                       |
| `email`      | str            | Email address                                |
| `phone`      | str            | Phone number                                 |
| `birthDate`  | str            | Date of birth (ISO format)                   |
| `image`      | str            | Profile image URL                            |
| `bloodGroup` | str            | Blood group                                  |
| `height`     | float          | Height in cm                                 |
| `weight`     | float          | Weight in kg                                 |
| `eyeColor`   | str            | Eye colour                                   |
| `hair`       | dict           | Hair colour and type                         |
| `university` | str            | University attended                          |
| `role`       | str            | System role (admin / moderator / user)       |
| `company`    | dict (filtered)| Allowed sub-fields: name, department, title  |

**Blocked fields (always stripped before LLM context or response)**:

| Field        | Reason                                          |
|--------------|-------------------------------------------------|
| `password`   | Authentication credential                       |
| `address`    | Private residential address                     |
| `bank`       | Financial data (card numbers, IBAN, currency)   |
| `ssn`        | Social Security Number                          |
| `ein`        | Employer Identification Number                  |
| `crypto`     | Cryptocurrency wallet and network details       |
| `ip`         | Private network identifier                      |
| `macAddress` | Hardware device identifier                      |
| `userAgent`  | Browser/device fingerprint                      |
| `maidenName` | Privacy risk                                    |

**Customer name index** (built at startup): a dict mapping lowercased tokens (full name, first name, last name) to lists of SafeCustomer records, enabling O(1) deterministic lookup.

---

### ChatRequest

| Field   | Type | Constraints                                          |
|---------|------|------------------------------------------------------|
| `query` | str  | Non-empty, non-whitespace; min_length=1; strip_whitespace=True |

---

### ChatResponse

Three fields, always present in every response.

| Field        | Type           | Notes                                           |
|--------------|----------------|-------------------------------------------------|
| `answer`     | str \| null    | LLM-generated answer; null on rejection/error   |
| `confidence` | float 0.0–1.0  | Retrieval quality score (see Confidence Scoring) |
| `error`      | str \| null    | Error message; null on success                  |

**Invariants**:
- `answer` and `error` are never both non-null.
- `confidence` is always present and always in [0.0, 1.0].

---

## Pipeline State Machine

```
Query received
  │
  ▼
Safety gate ──── FAIL ──→ ChatResponse(answer=null, confidence=0.0,
  │                        error="Request rejected: sensitive information cannot be disclosed")
  │ PASS
  ▼
embed_query (async, OpenAI text-embedding-3-small)
  │
  ├─→ retrieve_products (numpy cosine sim, threshold=0.30)
  │     → matched_products: list[dict], product_score: float
  │
  └─→ extract_name_tokens (plain split) → lookup_customers (dict index)
        → matched_customers: list[dict], customer_confidence: float
  │
  ▼
Both empty? ──→ ChatResponse(answer=null, confidence=0.0,
                              error="No relevant information found for your query")
  │
  │ At least one non-empty
  ▼
Single LLM call (gpt-4o-mini) with PRODUCTS + CUSTOMERS context blocks
  │
  └─→ ChatResponse(answer=..., confidence=..., error=null)
```

---

## Confidence Scoring Rules

| Condition                         | confidence value                          |
|-----------------------------------|-------------------------------------------|
| Products found only               | Product cosine similarity score           |
| Customers found only (full match) | 1.0                                       |
| Customers found only (partial)    | 0.5                                       |
| Both found                        | `max(product_score, customer_confidence)` |
| No context found                  | 0.0                                       |
| Safety rejection                  | 0.0                                       |
| AI service error                  | 0.0                                       |

**Note on customer full-name confidence**: A full-name match (confidence 1.0) occurs when the lowercased joined tokens of the query exactly match an entry in the customer name index. For queries with leading words (e.g., "Who is Emily Johnson?"), tokens include "who", "is" — the joined string won't match, resulting in partial confidence (0.5). Bare name queries ("Emily Johnson") produce full-name matches (1.0).
