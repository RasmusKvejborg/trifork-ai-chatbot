def extract_name_tokens(query: str) -> list[str]:
    return [t.strip("?!.,").lower() for t in query.split() if t.strip("?!.,")]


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
