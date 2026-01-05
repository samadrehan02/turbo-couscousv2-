import json
import uuid
from pathlib import Path
from app.chroma_store import portfolio_guidelines_collection

with open(Path(r"D:\DeutschProject\PortfolioGuidelines.json"), encoding="utf-8") as f:
    data = json.load(f)

documents = []
metadatas = []
ids = []

for category, block in data.items():
    keywords = block.get("keywords", [])

    for guideline in block.get("guidelines", []):
        condition = guideline.get("condition", "")

        ai_action = guideline.get("ai_action") or ""
        rule = guideline.get("rule") or ""
        explanation = guideline.get("explanation") or ""

        doc_text = "\n".join([
            f"Category: {category}",
            f"Keywords: {', '.join(keywords)}",
            f"Condition: {condition}",
        ])

        documents.append(doc_text)

        metadatas.append({
            "category": category,
            "keywords": ", ".join(keywords),
            "condition": condition,
            "sql_template": ai_action,   # always str
            "rule": rule,               # always str
            "explanation": explanation  # always str
        })

        ids.append(str(uuid.uuid4()))

portfolio_guidelines_collection.add(
    documents=documents,
    metadatas=metadatas,
    ids=ids
)

print(f"Ingested {len(ids)} portfolio guidelines")
