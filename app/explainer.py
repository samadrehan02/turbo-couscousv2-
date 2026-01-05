import ollama
from pathlib import Path

EXPLAIN_MODEL = "llama3.1"
PROMPT_PATH = Path(__file__).parent / "prompts" / "explain.txt"


def explain(question: str, rows: list[dict]) -> str:
    prompt = PROMPT_PATH.read_text(encoding="utf-8")

    response = ollama.chat(
        model=EXPLAIN_MODEL,
        messages=[
            {"role": "system", "content": prompt},
            {
                "role": "user",
                "content": (
                    f"Question:\n{question}\n\n"
                    f"Data:\n{rows}"
                ),
            },
        ],
    )

    return response["message"]["content"].strip()
