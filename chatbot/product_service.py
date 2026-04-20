import numpy as np

_SIMILARITY_THRESHOLD = 0.30
_EMBEDDING_MODEL = "text-embedding-3-small"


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
