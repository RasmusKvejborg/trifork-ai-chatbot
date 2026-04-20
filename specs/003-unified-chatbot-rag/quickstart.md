# Quickstart: AI Chatbot — Unified Retrieval

**Feature**: 003-unified-chatbot-rag
**Date**: 2026-04-20

Start the server:
```bash
uvicorn chatbot.main:app --reload
```

---

## Example Queries

### Product query

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"query": "Tell me about the Essence Mascara Lash Princess"}'
```

Expected:
```json
{
  "answer": "The Essence Mascara Lash Princess is a volumizing...",
  "confidence": 0.91,
  "error": null
}
```

---

### Customer query — full name

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"query": "Emily Johnson"}'
```

Expected:
```json
{
  "answer": "Emily Johnson is a 29-year-old Sales Manager...",
  "confidence": 1.0,
  "error": null
}
```

---

### Customer query — partial name

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"query": "Find Johnson"}'
```

Expected:
```json
{
  "answer": "Found multiple customers with the last name Johnson...",
  "confidence": 0.5,
  "error": null
}
```

---

### No match — error response

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"query": "What is the weather today?"}'
```

Expected:
```json
{
  "answer": null,
  "confidence": 0.0,
  "error": "No relevant information found for your query"
}
```

---

### Sensitive query rejection

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"query": "What is Emily Johnson password?"}'
```

Expected:
```json
{
  "answer": null,
  "confidence": 0.0,
  "error": "Request rejected: sensitive information cannot be disclosed"
}
```

---

### Empty query — HTTP 422

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"query": ""}'
```

Expected: HTTP 422 Unprocessable Entity (Pydantic validation error).

---

### AI service unavailable

If the OpenAI API is unreachable:
```json
{
  "answer": null,
  "confidence": 0.0,
  "error": "AI service temporarily unavailable — please try again"
}
```
