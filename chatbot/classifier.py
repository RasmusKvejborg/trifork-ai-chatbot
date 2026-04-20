import numpy as np

from . import customer_service, product_service
from .models import ChatResponse

_CHAT_MODEL = "gpt-4o-mini"

_SYSTEM_PROMPT = """\
You are an internal assistant for support and sales staff.

You have access to two data sources retrieved for this query:
- PRODUCTS: Items from the product catalogue (may be empty)
- CUSTOMERS: Customer records matching names in the query (may be empty)

Rules:
- Answer only from the provided data. Never invent or speculate.
- If the question is about a customer, use the CUSTOMERS section.
- If the question is about a product, use the PRODUCTS section.
- If the question involves both, use both sections.
- If neither section contains enough information, say so clearly.\
"""


def _build_llm_context(products: list[dict], customers: list[dict]) -> str:
    if products:
        product_lines = [
            f"- {p.get('title', '')} | {p.get('description', '')} "
            f"| Category: {p.get('category', '')} | Brand: {p.get('brand', '')} "
            f"| Price: {p.get('price', '')} | Tags: {', '.join(p.get('tags', []))}"
            for p in products
        ]
        products_block = "PRODUCTS:\n" + "\n".join(product_lines)
    else:
        products_block = "PRODUCTS: (no relevant products found)"

    if customers:
        customer_blocks = [
            "\n".join(f"  {k}: {v}" for k, v in c.items())
            for c in customers
        ]
        customers_block = "CUSTOMERS:\n" + "\n\n".join(customer_blocks)
    else:
        customers_block = "CUSTOMERS: (no matching customer records found)"

    return f"{products_block}\n\n{customers_block}"


async def _generate_response(
    query: str,
    products: list[dict],
    customers: list[dict],
    client,
) -> str:
    context = _build_llm_context(products, customers)
    response = await client.chat.completions.create(
        model=_CHAT_MODEL,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"{context}\n\nQuestion: {query}"},
        ],
        max_tokens=512,
        temperature=0.2,
    )
    return response.choices[0].message.content.strip()


async def route(
    query: str,
    client,
    products: list,
    product_index: np.ndarray,
    customer_index: dict,
) -> ChatResponse:
    try:
        query_vec = await product_service.embed_query(query, client)
        matched_products, product_score = product_service.retrieve_products(
            query_vec, product_index, products
        )
    except Exception:
        return ChatResponse(
            answer=None,
            confidence=0.0,
            error="AI service temporarily unavailable — please try again",
        )

    name_tokens = customer_service.extract_name_tokens(query)
    matched_customers, customer_confidence = customer_service.lookup_customers(
        name_tokens, customer_index
    )

    if not matched_products and not matched_customers:
        return ChatResponse(
            answer=None,
            confidence=0.0,
            error="No relevant information found for your query",
        )

    if matched_products and matched_customers:
        confidence = round(max(product_score, customer_confidence), 4)
    elif matched_products:
        confidence = round(product_score, 4)
    else:
        confidence = customer_confidence

    try:
        answer = await _generate_response(query, matched_products, matched_customers, client)
        return ChatResponse(answer=answer, confidence=confidence, error=None)
    except Exception:
        return ChatResponse(
            answer=None,
            confidence=0.0,
            error="AI service temporarily unavailable — please try again",
        )
