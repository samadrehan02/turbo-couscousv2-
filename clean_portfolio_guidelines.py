import json
import re
from pathlib import Path

INPUT_FILE = Path("PortfolioGuidelines.json")
OUTPUT_FILE = Path("PortfolioGuidelines.cleaned.json")

SQL_START = re.compile(r"\b(select|with|exec)\b", re.IGNORECASE)

def extract_sql(text: str) -> str | None:
    """
    Extracts the first valid SQL/EXEC block from text.
    Returns None if no executable SQL is found.
    """
    if not text:
        return None

    text = text.strip()

    # If already pure SQL, return as-is
    if text.lower().startswith(("select", "with", "exec")):
        return text.rstrip(";") + ";"

    # Try to find first SQL keyword
    match = SQL_START.search(text)
    if not match:
        return None

    sql = text[match.start():].strip()

    # Ensure it ends with semicolon
    if not sql.endswith(";"):
        sql += ";"

    return sql


def main():
    raw = json.loads(INPUT_FILE.read_text(encoding="utf-8"))
    cleaned = {}
    failures = []

    for category, block in raw.items():
        cleaned_block = {
            "keywords": block.get("keywords", []),
            "guidelines": []
        }

        for idx, guideline in enumerate(block.get("guidelines", [])):
            ai_action = guideline.get("ai_action", "")
            cleaned_sql = extract_sql(ai_action)

            if ai_action and not cleaned_sql:
                failures.append({
                    "category": category,
                    "index": idx,
                    "ai_action": ai_action
                })
                continue

            new_guideline = dict(guideline)

            if cleaned_sql:
                new_guideline["ai_action"] = cleaned_sql
            else:
                new_guideline.pop("ai_action", None)

            cleaned_block["guidelines"].append(new_guideline)

        cleaned[category] = cleaned_block

    if failures:
        print("\nERROR: Some guidelines contain non-recoverable ai_action values:\n")
        for f in failures:
            print(f"- Category: {f['category']} | Guideline #{f['index']}")
            print(f"  ai_action: {f['ai_action']}\n")

        raise SystemExit(
            "Fix the above entries manually. "
            "Script refused to guess SQL."
        )

    OUTPUT_FILE.write_text(
        json.dumps(cleaned, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print(f"✔ Cleaned guidelines written to: {OUTPUT_FILE}")
    print("Next steps:")
    print("1. Delete chroma_db/")
    print("2. Replace PortfolioGuidelines.json with the cleaned file")
    print("3. Re-run ingest_portfolio.py")
    print("4. Restart FastAPI")


if __name__ == "__main__":
    main()
