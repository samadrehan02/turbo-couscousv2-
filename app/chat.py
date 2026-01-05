import ollama

CHAT_SYSTEM_PROMPT = """You are a helpful, polite assistant.
Respond naturally to greetings and general conversation.
Do NOT mention databases, SQL, or missing data.
Keep replies short and friendly.
"""

def chat_response(question: str) -> str:
    resp = ollama.chat(
        model="dolphin3:8b",
        messages=[
            {"role": "system", "content": CHAT_SYSTEM_PROMPT},
            {"role": "user", "content": question}
        ]
    )
    return resp["message"]["content"]
