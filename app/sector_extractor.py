import re

def extract_sector_name(question: str) -> str | None:
    patterns = [
        r"in\s+([a-zA-Z\s]+)\s+sector",
        r"([a-zA-Z\s]+)\s+sector",
    ]

    q = question.lower()

    for p in patterns:
        m = re.search(p, q)
        if m:
            return m.group(1).strip()

    return None
