import numpy as np

from .models import ChatResponse

_SIMILARITY_THRESHOLD = 0.30
_EMBEDDING_MODEL = "text-embedding-3-small"
_CHAT_MODEL = "gpt-4o-mini"

_SYSTEM_PROMPT = (
    "You are a product assistant. Answer the user's question using ONLY the product "
    "information provided in the context below. If the context does not contain enough "
    "information to answer, respond with exactly: \"I don't have enough information about "
    "that product.\"\n\nDo not speculate or invent product details."
)


async def embed_query(query: str, client) -> np.ndarray:
    response = await client.embeddings.create(model=_EMBEDDING_MODEL, input=[query])
    vec = np.array(response.data[0].embedding, dtype=np.float32)
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    return vec


def retrieve_products(
    query_vec: np.ndarray,
    product_index: np.ndarray,
    products: list,
    top_k: int = 3,
) -> tuple[list[dict], float]:
    scores = product_index @ query_vec
    top_indices = np.argsort(scores)[::-1][:top_k]
    max_score = float(scores[top_indices[0]])
    if max_score < _SIMILARITY_THRESHOLD:
        return [], max_score
    return [products[i] for i in top_indices], max_score


async def generate_answer(query: str, context_products: list[dict], client) -> str:
    context = "\n\n".join(
        f"Product: {p.get('title', '')}\n"
        f"Description: {p.get('description', '')}\n"
        f"Category: {p.get('category', '')}\n"
        f"Brand: {p.get('brand', '')}\n"
        f"Price: {p.get('price', '')}\n"
        f"Tags: {', '.join(p.get('tags', []))}"
        for p in context_products
    )
    response = await client.chat.completions.create(
        model=_CHAT_MODEL,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {query}"},
        ],
        max_tokens=512,
        temperature=0.2,
    )
    return response.choices[0].message.content.strip()


async def handle_product_query(
    query: str,
    products: list,
    product_index: np.ndarray,
    client,
) -> ChatResponse:
    try:
        query_vec = await embed_query(query, client)
        matched, score = retrieve_products(query_vec, product_index, products)
        if not matched:
            return ChatResponse(
                answer=None,
                source="products",
                confidence=round(score, 4),
                error="No relevant product information found for your query",
            )
        answer = await generate_answer(query, matched, client)
        return ChatResponse(
            answer=answer,
            source="products",
            confidence=round(score, 4),
            error=None,
        )
    except Exception:
        return ChatResponse(
            answer=None,
            source=None,
            confidence=0.0,
            error="AI service temporarily unavailable — please try again",
        )
