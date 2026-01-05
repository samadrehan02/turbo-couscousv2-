from app.sql_builders import build_sector_comparison_sql

def build_sql_for_intent(intent: str, *, user_id: int) -> dict:
    if intent in {"sector_comparison", "comparison", "size_comparison"}:
        return {
            "sql": build_sector_comparison_sql(),
            "params": [user_id],
            "allow_exec": True
        }

    raise ValueError(f"No SQL builder for intent: {intent}")
