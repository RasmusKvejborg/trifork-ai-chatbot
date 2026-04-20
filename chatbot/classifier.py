import re

import numpy as np

from . import customer_service, product_service, safety
from .models import ChatResponse

_CUSTOMER_INTENT = re.compile(
    r"who\s+is|find\s+customer|tell\s+me\s+about|customer\s+named|look\s+up\s+customer",
    re.IGNORECASE,
)


async def route(
    query: str,
    client,
    products: list,
    product_index: np.ndarray,
    customer_index: dict,
) -> ChatResponse:
    if safety.is_sensitive(query):
        return ChatResponse(
            answer=None,
            source=None,
            confidence=0.0,
            error="Request rejected: sensitive information cannot be disclosed",
        )

    if _CUSTOMER_INTENT.search(query):
        return await customer_service.handle_customer_query(query, customer_index, client)

    try:
        return await product_service.handle_product_query(query, products, product_index, client)
    except Exception:
        return ChatResponse(
            answer=None,
            source=None,
            confidence=0.0,
            error="Query is outside the scope of this assistant",
        )
