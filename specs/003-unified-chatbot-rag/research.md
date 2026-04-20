# Research: AI Chatbot — Unified Retrieval with Single LLM Call

**Feature**: 003-unified-chatbot-rag  
**Date**: 2026-04-20

---

## D1: Unified Retrieval vs. Intent-Classified Routing

**Decision**: Always retrieve from both product index and customer index for every non-rejected query, then pass both contexts to a single LLM call.

**Rationale**: Intent classification with keyword matching is fragile (misses synonyms, cross-domain queries). Retrieving both datasets is cheap (numpy dot product + dict lookup), and the LLM can reliably select relevant context from a structured prompt. This eliminates the `_CUSTOMER_INTENT` regex branch entirely.

**Alternatives considered**: Keep keyword routing but add a second retrieval fallback — rejected because it adds complexity without removing the core fragility.

---

## D2: Source Field Determined Deterministically

**Decision**: The `source` response field is set by which retrieval paths returned non-empty results, not by asking the LLM what it used.

| Products found | Customers found | source       |
|----------------|-----------------|--------------|
| Yes            | Yes             | `"both"`     |
| Yes            | No              | `"products"` |
| No             | Yes             | `"customers"`|
| No             | No              | `null`       |

**Rationale**: Letting the LLM report source would violate Constitution Principle IV (deterministic backend logic). The cosine similarity threshold (0.30) and exact name matching are already precise enough that the source value is accurate in practice: customer queries do not produce high-scoring product matches; product queries do not produce customer name matches.

**Alternatives considered**: Structured JSON output from LLM — rejected as unnecessary complexity when deterministic derivation is accurate.

---

## D3: Confidence Scoring

**Decision**:
- Product confidence = max cosine similarity score from top-K results (0.0 if below threshold).
- Customer confidence = 1.0 (full name match) or 0.5 (first/last name only).
- When source is `"both"`, confidence = `max(product_score, customer_confidence)`.

**Rationale**: Cosine similarity directly measures retrieval relevance. Customer confidence uses a simple categorical scale since deterministic matching has no gradient score. Taking the max for `"both"` avoids diluting a high-confidence retrieval with a lower one.

**Alternatives considered**: Average of both scores — rejected because a high-confidence product hit should not be penalised by a lower customer partial match.

---

## D4: Single LLM Prompt Design

**Decision**: System prompt instructs the LLM to use PRODUCTS for product questions, CUSTOMERS for customer questions, and both for cross-domain questions. User message contains structured context blocks (PRODUCTS: ..., CUSTOMERS: ...) followed by the question.

**Rationale**: Structured context blocks make it easy for the LLM to identify which source contains relevant data. The explicit rules in the system prompt prevent the LLM from mixing contexts inappropriately or hallucinating.

**Alternatives considered**: Two separate user messages (one per context) — rejected because a single structured message is simpler and gives the LLM full visibility of both contexts in one shot.

---

## D5: Product Similarity Threshold

**Decision**: Retain the 0.30 cosine similarity threshold from the previous implementation. Products with max score below 0.30 are excluded from the LLM context (empty list).

**Rationale**: Validated in spec clarification (Q5). Thresholds below 0.30 produce low-relevance results that confuse the LLM; above 0.30 excludes legitimate near-matches. This threshold also ensures that cross-domain queries ("Find Johnson") do not accidentally include irrelevant products in the LLM context.

**Alternatives considered**: 0.25 (more inclusive) — rejected; 0.35 (more strict) — rejected. 0.30 remains the validated default.
