# Quickstart: AI Chatbot (RAG + Deterministic Customer Lookup)

**Branch**: `003-ai-chatbot-rag`
**Date**: 2026-04-20

---

## Prerequisites

- Python 3.11+
- An OpenAI API key
- `products.json` and `customers.json` in the repository root

---

## Setup

```bash
# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env and set OPENAI_API_KEY=sk-...
```

---

## Run the Server

```bash
uvicorn chatbot.main:app --reload
```

On startup the server:
1. Loads `products.json` and `customers.json` from the repository root
2. Builds product embeddings via OpenAI (~1–2 seconds, ~194 API calls)
3. Builds the customer name index in memory
4. Starts accepting requests on `http://localhost:8000`

---

## Query the Chatbot

```bash
# Product query (RAG)
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"query": "Tell me about the Red Lipstick"}'

# Customer query (deterministic lookup + AI formatting)
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"query": "Who is Emily Johnson?"}'

# Sensitive query — will be rejected before any data access
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"query": "What is Emily Johnson'\''s password?"}'
```

---

## Project Layout

```text
chatbot/
├── main.py               # FastAPI app entry point; POST /chat route
├── models.py             # Pydantic schemas: ChatRequest, ChatResponse
├── data_loader.py        # Loads JSON files; builds product embeddings + customer name index at startup
├── safety.py             # Intent-based sensitive query detection (pattern matching, deterministic)
├── classifier.py         # Keyword-based query intent classification (product / customer / out-of-scope)
├── product_service.py    # RAG: embed query → cosine similarity → top-3 retrieval → OpenAI answer
└── customer_service.py   # Name lookup → SafeCustomer filtering → OpenAI formatting

products.json             # Product data source (repo root)
customers.json            # Customer data source (repo root)
requirements.txt          # fastapi uvicorn openai numpy python-dotenv pydantic
.env.example              # OPENAI_API_KEY=
```

---

## Environment Variables

| Variable         | Required | Description                          |
|------------------|----------|--------------------------------------|
| `OPENAI_API_KEY` | Yes      | OpenAI API key for embeddings + chat  |

---

## Response Shape

Every response always contains all four fields:

```json
{
  "answer": "string or null",
  "source": "products | customers | null",
  "confidence": 0.0,
  "error": "string or null"
}
```

See `specs/002-ai-chatbot-rag/contracts/chat.md` for the full contract and all error strings.

---

## Interactive Docs

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
