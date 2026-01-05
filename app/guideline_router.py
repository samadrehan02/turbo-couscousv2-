from app.chroma_store import portfolio_guidelines_collection

SIMILARITY_THRESHOLD = 0.4 

def find_portfolio_guideline(question: str) -> dict | None:
    res = portfolio_guidelines_collection.query(
        query_texts=[question],
        n_results=3
    )

    print("\n=== GUIDELINE QUERY DEBUG ===")
    print("Question:", question)
    print("Distances:", res.get("distances"))
    print("Metadatas:", res.get("metadatas"))
    print("============================\n")

    if not res["metadatas"] or not res["metadatas"][0]:
        return None

    distance = res["distances"][0][0]

    if distance > SIMILARITY_THRESHOLD:
        return None

    return res["metadatas"][0][0]
