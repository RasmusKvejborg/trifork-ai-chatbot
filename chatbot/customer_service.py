import re

from .models import ChatResponse

_CHAT_MODEL = "gpt-4o-mini"

_INTENT_STRIP = re.compile(
    r"who\s+is|find\s+customer|tell\s+me\s+about|customer\s+named|look\s+up\s+customer",
    re.IGNORECASE,
)

_SYSTEM_PROMPT = (
    "You are a customer information assistant. Summarise the customer data provided below "
    "in a clear, friendly paragraph. Use only the information given — do not speculate or "
    "invent any details. If multiple customers are listed, describe each one clearly. "
    "If a field is not present, do not mention it."
)


def extract_name_tokens(query: str) -> list[str]:
    cleaned = _INTENT_STRIP.sub("", query)
    return [t.strip("?!.,").lower() for t in cleaned.split() if t.strip("?!.,")]


def lookup_customers(
    name_tokens: list[str],
    customer_index: dict,
) -> tuple[list[dict], float]:
    if not name_tokens:
        return [], 0.0

    full_name = " ".join(name_tokens)
    if full_name in customer_index:
        return customer_index[full_name], 1.0

    matches: list[dict] = []
    for token in name_tokens:
        if token in customer_index:
            for record in customer_index[token]:
                if record not in matches:
                    matches.append(record)

    if matches:
        return matches, 0.5

    return [], 0.0


async def format_customer_response(
    query: str,
    customers: list[dict],
    client,
) -> str:
    context = "\n\n".join(
        "\n".join(f"{k}: {v}" for k, v in c.items()) for c in customers
    )
    response = await client.chat.completions.create(
        model=_CHAT_MODEL,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"Customer data:\n{context}\n\nQuestion: {query}"},
        ],
        max_tokens=512,
        temperature=0.2,
    )
    return response.choices[0].message.content.strip()


async def handle_customer_query(
    query: str,
    customer_index: dict,
    client,
) -> ChatResponse:
    tokens = extract_name_tokens(query)
    customers, confidence = lookup_customers(tokens, customer_index)

    if not customers:
        return ChatResponse(
            answer=None,
            source="customers",
            confidence=0.0,
            error="No customer record found matching the provided name",
        )

    try:
        answer = await format_customer_response(query, customers, client)
        return ChatResponse(
            answer=answer,
            source="customers",
            confidence=confidence,
            error=None,
        )
    except Exception:
        return ChatResponse(
            answer=None,
            source=None,
            confidence=0.0,
            error="AI service temporarily unavailable — please try again",
        )
