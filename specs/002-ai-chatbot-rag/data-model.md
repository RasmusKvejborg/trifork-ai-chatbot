# Data Model: AI Chatbot with RAG and Deterministic Customer Lookup

**Phase**: 1 — Design
**Branch**: `003-ai-chatbot-rag`
**Date**: 2026-04-20

---

## Entities

### Product (source: `products.json`)

Represents a company product. Used as the semantic retrieval corpus for RAG.

| Field                  | Type        | Notes                                          |
|------------------------|-------------|------------------------------------------------|
| `id`                   | int         | Unique product identifier                      |
| `title`                | str         | Product name                                   |
| `description`          | str         | Full product description                       |
| `category`             | str         | Product category (e.g., "beauty", "furniture") |
| `brand`                | str \| None | Brand name; absent on some grocery items       |
| `price`                | float       | Retail price in USD                            |
| `discountPercentage`   | float       | Current discount percentage (0–100)            |
| `rating`               | float       | Average customer rating (0–5)                  |
| `stock`                | int         | Units currently available                      |
| `availabilityStatus`   | str         | e.g., "In Stock", "Low Stock"                  |
| `tags`                 | list[str]   | Keyword tags used in corpus text               |
| `sku`                  | str         | Stock-keeping unit identifier                  |
| `warrantyInformation`  | str         | Warranty description                           |
| `shippingInformation`  | str         | Shipping time estimate                         |
| `returnPolicy`         | str         | Return policy description                      |
| `minimumOrderQuantity` | int         | Minimum units per order                        |
| `reviews`              | list[Review]| Customer reviews                               |

**Review sub-entity**:

| Field          | Type | Notes                   |
|----------------|------|-------------------------|
| `rating`       | int  | 1–5 stars               |
| `comment`      | str  | Review text             |
| `reviewerName` | str  | Reviewer display name   |

**RAG corpus text** (built at startup, one entry per product):
```
"{title}. {description}. Category: {category}. Brand: {brand}. Tags: {', '.join(tags)}."
```

**In-memory vector index**: `numpy.ndarray` of shape `(N, 1536)`, L2-normalised, enabling cosine similarity via dot product. `N` = total product count (194 in current data).

---

### SafeCustomer (derived from `customers.json`)

A customer record with all sensitive fields removed. This is the only representation of customer data that passes to the LLM or appears in any response.

**Safe fields (allowlisted)**:

| Field        | Type                      | Notes                                        |
|--------------|---------------------------|----------------------------------------------|
| `id`         | int                       | Unique customer identifier                   |
| `firstName`  | str                       | First name                                   |
| `lastName`   | str                       | Last name                                    |
| `age`        | int                       | Age in years                                 |
| `gender`     | str                       | Gender                                       |
| `email`      | str                       | Contact email                                |
| `phone`      | str                       | Contact phone number                         |
| `birthDate`  | str                       | Date of birth                                |
| `image`      | str                       | Profile image URL                            |
| `bloodGroup` | str                       | Blood group                                  |
| `height`     | float                     | Height in cm                                 |
| `weight`     | float                     | Weight in kg                                 |
| `eyeColor`   | str                       | Eye color                                    |
| `hair`       | {color: str, type: str}   | Hair color and type                          |
| `university` | str                       | University attended                          |
| `company`    | {name, department, title} | Employer details — three safe sub-fields only |
| `role`       | str                       | System role (admin / moderator / user)       |

**Blocked fields (always stripped before LLM or response)**:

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

The API input payload.

| Field   | Type | Constraints          | Notes                  |
|---------|------|----------------------|------------------------|
| `query` | str  | Required, non-empty  | Natural language query |

Validation: empty or whitespace-only strings are rejected with HTTP 422 before reaching any business logic.

---

### ChatResponse

The structured JSON output for every request. All four fields are always present.

| Field        | Type                              | Notes                                                      |
|--------------|-----------------------------------|------------------------------------------------------------|
| `answer`     | str \| None                       | AI-generated answer, or null if unavailable/rejected       |
| `source`     | "products" \| "customers" \| None | Which data source was consulted                            |
| `confidence` | float                             | Retrieval or lookup quality score, 0.0–1.0                 |
| `error`      | str \| None                       | Human-readable error, null on success                      |

**Confidence rules**:

| Scenario                             | `confidence` value         |
|--------------------------------------|---------------------------|
| Product query — above threshold       | max cosine similarity score |
| Product query — below threshold (0.30)| actual similarity score    |
| Customer exact name match             | 1.0                        |
| Customer partial name match           | 0.5                        |
| Rejected / AI failure / out-of-scope  | 0.0                        |

**Invariant**: `answer` and `error` are never both non-null simultaneously.

---

## Classification State Machine

Each query passes through three deterministic stages in order:

```
Query received
    │
    ▼
[1] Safety gate (pattern matching)
    │── SENSITIVE → reject (answer: null, source: null, confidence: 0.0)
    │
    ▼
[2] Customer intent check (keyword matching)
    │── CUSTOMER KEYWORD found → name lookup → SafeCustomer filter → LLM format
    │── no match found after lookup → (answer: null, source: "customers", confidence: 0.0)
    │
    ▼
[3] Product RAG (default)
    │── similarity ≥ 0.30 → top-3 retrieval → LLM answer
    └── similarity < 0.30 → (answer: null, source: "products", confidence: <score>)
```

---

## Validation Rules

- **FR-011**: `confidence` is always in [0.0, 1.0].
- **FR-007**: All four ChatResponse fields are always present in every response.
- **FR-014**: Product queries with max similarity < 0.30 return `answer: null` without an LLM call.
- **FR-004**: SafeCustomer filtering is applied before the LLM receives any customer data.
- **FR-013**: Any OpenAI API exception returns a structured ChatResponse with `error: "AI service temporarily unavailable — please try again"`.

---

## Data Volume

| Source    | Count | Approx in-memory footprint                              |
|-----------|-------|---------------------------------------------------------|
| Products  | 194   | ~500 KB JSON + ~1.2 MB embeddings (194 × 1536 × 4 B)   |
| Customers | 208   | ~800 KB JSON                                            |

All data fits comfortably in process memory. No pagination or streaming required.
