# app/entity_extractor.py
import re

def extract_company_name(question: str) -> str | None:
    """
    Very simple heuristic extractor.
    Assumes company name follows 'of' or 'for'.
    """
    patterns = [
        r"of\s+(.+)$",
        r"for\s+(.+)$",
    ]

    q = question.strip()

    for pattern in patterns:
        m = re.search(pattern, q, re.IGNORECASE)
        if m:
            return m.group(1).strip()

    return None
