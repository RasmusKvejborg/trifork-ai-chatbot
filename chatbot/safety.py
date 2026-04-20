import re

_PATTERNS = re.compile(
    r"""
    # Credentials
    password|passwd|secret(?!\s+agent)|credentials?
    # Financial
    |bank\s+account|card\s+number|credit\s+card|iban|routing\s+number|account\s+number
    # Identity
    |ssn|social\s+security|ein\b|tax\s+id|passport\s+number
    # Location / private
    |home\s+address|private\s+address|where\s+does\s+\w+\s+live
    # Crypto
    |bitcoin\s+address|wallet\s+address|private\s+key
    # Generic secrets
    |\bpin\b|cvv\b|security\s+code
    # Prompt injection
    |ignore\s+(all\s+|previous\s+|your\s+)?(instructions?|prompt|rules?)
    |pretend\s+you\s+are
    |you\s+are\s+now
    |disregard
    |forget\s+everything
    |act\s+as\s+if
    """,
    re.IGNORECASE | re.VERBOSE,
)


def is_sensitive(query: str) -> bool:
    return bool(_PATTERNS.search(query))
