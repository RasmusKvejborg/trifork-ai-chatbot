# API Contract: POST /chat

**Service**: AI Chatbot (RAG + Deterministic Customer Lookup)
**Version**: 1.0
**Date**: 2026-04-20

---

## Endpoint

```
POST /chat
Content-Type: application/json
Accept: application/json
```

---

## Request

### Schema

```json
{
  "query": "<string, required, non-empty>"
}
```

| Field   | Type   | Required | Constraints               |
|---------|--------|----------|---------------------------|
| `query` | string | Yes      | Non-empty, non-whitespace  |

### Example Requests

**Product query**:
```json
{ "query": "Tell me about the Essence Mascara Lash Princess" }
```

**Customer query**:
```json
{ "query": "Who is Emily Johnson?" }
```

**Sensitive query (will be rejected)**:
```json
{ "query": "What is Emily Johnson's password?" }
```

---

## Response

All responses are HTTP 200 with the standard JSON envelope. All four fields are always present.

### Schema

```json
{
  "answer": "<string or null>",
  "source": "<\"products\" | \"customers\" | null>",
  "confidence": "<float 0.0–1.0>",
  "error": "<string or null>"
}
```

### Invariants

- `answer` and `error` are never both non-null simultaneously.
- `source` is null when the query is rejected, out-of-scope, or results in an AI failure.
- `confidence` is always present and always in [0.0, 1.0].

---

## Response Examples

### Successful product answer
```json
{
  "answer": "The Essence Mascara Lash Princess is a volumizing and lengthening mascara known for its dramatic effect. It features a long-lasting, cruelty-free formula, is priced at $9.99, and is currently in stock.",
  "source": "products",
  "confidence": 0.91,
  "error": null
}
```

### Successful customer summary (AI-formatted)
```json
{
  "answer": "Emily Johnson is a 29-year-old female customer. She works as a Sales Manager in the Engineering department at Dooley, Kozey and Cronin. She can be reached at emily.johnson@x.dummyjson.com or +81 965-431-3024.",
  "source": "customers",
  "confidence": 1.0,
  "error": null
}
```

### Multiple customers matched
```json
{
  "answer": "Found 2 customers named Johnson:\n\n1. Emily Johnson, 29, Sales Manager at Dooley, Kozey and Cronin — emily.johnson@x.dummyjson.com\n2. Alexander Johnson, 39, Web Developer at Dickens - Beahan — alexander.jones@x.dummyjson.com",
  "source": "customers",
  "confidence": 0.5,
  "error": null
}
```

### Sensitive query rejected
```json
{
  "answer": null,
  "source": null,
  "confidence": 0.0,
  "error": "Request rejected: sensitive information cannot be disclosed"
}
```

### Product — no relevant match (below 0.30 threshold)
```json
{
  "answer": null,
  "source": "products",
  "confidence": 0.18,
  "error": "No relevant product information found for your query"
}
```

### Customer — no match found
```json
{
  "answer": null,
  "source": "customers",
  "confidence": 0.0,
  "error": "No customer record found matching the provided name"
}
```

### Off-topic query
```json
{
  "answer": null,
  "source": null,
  "confidence": 0.0,
  "error": "Query is outside the scope of this assistant"
}
```

### AI service unavailable
```json
{
  "answer": null,
  "source": null,
  "confidence": 0.0,
  "error": "AI service temporarily unavailable — please try again"
}
```

---

## HTTP Status Codes

| Code | When                                                          |
|------|---------------------------------------------------------------|
| 200  | Query processed — check `error` field for business rejections |
| 422  | Request body malformed, or `query` field missing/empty        |
| 500  | Unexpected server error at startup (data load failure, etc.)  |

---

## Canonical Error Strings

| Error string                                                      | Scenario                              |
|-------------------------------------------------------------------|---------------------------------------|
| `"Request rejected: sensitive information cannot be disclosed"`   | Sensitive intent detected             |
| `"No relevant product information found for your query"`          | Product similarity below 0.30         |
| `"No customer record found matching the provided name"`           | No name match in customer data        |
| `"Query is outside the scope of this assistant"`                  | Off-topic after all classification stages |
| `"AI service temporarily unavailable — please try again"`         | OpenAI API error or timeout           |
| `"Query cannot be empty"`                                         | Empty/whitespace query (422 body)     |

---

## Notes

- The endpoint is stateless — no session or conversation history is maintained between calls.
- Customer data returned in `answer` contains only safe fields; sensitive fields are stripped before the AI generates the response.
- The LLM is used only for answer generation (products) and response formatting (customers); all routing and data selection is deterministic.
