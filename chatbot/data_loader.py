import json
from pathlib import Path

import numpy as np

_SAFE_CUSTOMER_FIELDS = {
    "id", "firstName", "lastName", "age", "gender", "email", "phone",
    "birthDate", "image", "bloodGroup", "height", "weight", "eyeColor",
    "hair", "university", "role",
}
_SAFE_COMPANY_FIELDS = {"name", "department", "title"}


def filter_customer(raw: dict) -> dict:
    safe = {k: v for k, v in raw.items() if k in _SAFE_CUSTOMER_FIELDS}
    if "company" in raw and isinstance(raw["company"], dict):
        safe["company"] = {k: v for k, v in raw["company"].items() if k in _SAFE_COMPANY_FIELDS}
    return safe


def load_products() -> list[dict]:
    data = json.loads(Path("products.json").read_text(encoding="utf-8"))
    return data["products"]


def load_customers() -> list[dict]:
    data = json.loads(Path("customers.json").read_text(encoding="utf-8"))
    return data["customers"]


def build_product_corpus(products: list[dict]) -> list[str]:
    texts = []
    for p in products:
        brand = p.get("brand", "")
        tags = ", ".join(p.get("tags", []))
        text = f"{p['title']}. {p['description']}. Category: {p['category']}."
        if brand:
            text += f" Brand: {brand}."
        if tags:
            text += f" Tags: {tags}."
        texts.append(text)
    return texts


def build_product_index(embeddings: list[list[float]]) -> np.ndarray:
    matrix = np.array(embeddings, dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1.0, norms)
    return matrix / norms


def build_customer_index(customers: list[dict]) -> dict[str, list[dict]]:
    index: dict[str, list[dict]] = {}
    for raw in customers:
        safe = filter_customer(raw)
        first = raw.get("firstName", "").lower().strip()
        last = raw.get("lastName", "").lower().strip()
        full = f"{first} {last}".strip()
        for key in {first, last, full}:
            if key:
                index.setdefault(key, []).append(safe)
    return index
