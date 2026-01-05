import ollama

TRANSLATION_MODEL = "llama3.1"

def translate_to_english(text: str) -> str:
    resp = ollama.chat(
        model=TRANSLATION_MODEL,
        messages=[
            {
                "role": "system",
                "content": "Translate the following text to English. Output only the translation."
            },
            {
                "role": "user",
                "content": text
            }
        ],
    )
    return resp["message"]["content"].strip()
