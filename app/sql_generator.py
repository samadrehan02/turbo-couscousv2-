import ollama
from pathlib import Path

SQL_MODEL = "llama3.1"
PROMPT_PATH = Path(__file__).parent / "prompts" / "sql.txt"


def generate_sql(
    question: str,
    intent: str,
    rule: str,
    schema: str
) -> str:
    prompt = PROMPT_PATH.read_text(encoding="utf-8").format(
        intent=intent,
        rule=rule.strip(),
        schema=schema.strip()
    )

    response = ollama.chat(
        model=SQL_MODEL,
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": question}
        ],
    )

    sql = response["message"]["content"].strip()

    s = sql.lower().lstrip()
    if not (s.startswith("select") or s.startswith("with")):
        raise ValueError(f"Non-SELECT SQL generated: {sql}")

    return sql