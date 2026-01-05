import ollama

EMBEDDING_MODEL = "nomic-embed-text"

def embed(texts: list[str]) -> list[list[float]]:
    return [
        ollama.embeddings(
            model=EMBEDDING_MODEL,
            prompt=text
        )["embedding"]
        for text in texts
    ]
