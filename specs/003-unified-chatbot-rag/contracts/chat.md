# API Contract: POST /chat

**Service**: AI Chatbot (Unified Retrieval + Single LLM Call)
**Version**: 2.0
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

| Field   | Type   | Required | Constraints               |
|---------|--------|----------|---------------------------|
| `query` | string | Yes      | Non-empty, non-whitespace |

---

## Response

All responses are HTTP 200 with the standard JSON envelope. All three fields always present.

| Field        | Type           |
|--------------|----------------|
| `answer`     | string \| null |
| `confidence` | float 0.0–1.0  |
| `error`      | string \| null |

**Invariants**:
- `answer` and `error` are never both non-null.
- `confidence` is always present and always in [0.0, 1.0].

---

## Response Examples

### Successful product answer

```json
{
  "answer": "The Essence Mascara Lash Princess is a volumizing mascara priced at $9.99.",
  "confidence": 0.91,
  "error": null
}
```

### Successful customer summary

```json
{
  "answer": "Emily Johnson is a 29-year-old Sales Manager at Dooley, Kozey and Cronin.",
  "confidence": 1.0,
  "error": null
}
```

### Multiple customers matched

```json
{
  "answer": "Found 2 customers with the last name Johnson: Emily Johnson (Sales Manager) and Alexander Johnson (Web Developer).",
  "confidence": 0.5,
  "error": null
}
```

### Cross-domain answer

```json
{
  "answer": "Emily Johnson is a Sales Manager... The following beauty products are available...",
  "confidence": 0.91,
  "error": null
}
```

### Sensitive query rejected

```json
{
  "answer": null,
  "confidence": 0.0,
  "error": "Request rejected: sensitive information cannot be disclosed"
}
```

### No relevant context found

```json
{
  "answer": null,
  "confidence": 0.0,
  "error": "No relevant information found for your query"
}
```

### AI service unavailable

```json
{
  "answer": null,
  "confidence": 0.0,
  "error": "AI service temporarily unavailable — please try again"
}
```

---

## HTTP Status Codes

| Code | When                                                          |
|------|---------------------------------------------------------------|
| 200  | Query processed — check `error` field for business rejections |
| 422  | `query` field missing, empty, or whitespace-only              |
| 500  | Startup failure (missing data files, no API key)              |

---

## Canonical Error Strings

| Error string                                                    | Scenario                        |
|-----------------------------------------------------------------|---------------------------------|
| `"Request rejected: sensitive information cannot be disclosed"` | Safety gate triggered           |
| `"No relevant information found for your query"`                | Both retrievals returned empty  |
| `"AI service temporarily unavailable — please try again"`       | OpenAI API error                |
