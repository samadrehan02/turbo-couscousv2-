from app.chroma_store import resolve_intent, resolve_comparison_type
import re

_GREETINGS = re.compile(
    r"\b("
    r"hi|hello|hey|hallo|guten morgen|guten tag|guten abend|"
    r"wie geht|was geht|servus|moin"
    r")\b",
    re.IGNORECASE
)

def is_greeting(text: str) -> bool:
    return bool(_GREETINGS.search(text))

def classify_intent(question: str) -> dict:
    if is_greeting(question):
        return {
            "intent": "chat",
            "needs_sql": False
        }
    base = resolve_intent(question)

    if base["intent"] == "comparison":
        subtype = resolve_comparison_type(question)
        return {
            "intent": subtype,
            "needs_sql": True
        }

    return {
        "intent": base["intent"],
        "needs_sql": base.get("needs_sql", False)
    }
