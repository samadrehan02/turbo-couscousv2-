import chromadb
from chromadb.config import Settings
from pathlib import Path
import ollama
import math
import uuid
import logging
from typing import Optional, Union

# Configure logging
logger = logging.getLogger(__name__)

# Configuration - will be moved to config.py later
CHROMA_PATH = Path(__file__).parent.parent / "chroma_db"
DEFAULT_EMBED_MODEL = "nomic-embed-text"
SIMILARITY_THRESHOLD = 0.4  # Minimum cosine similarity for matches


class OllamaEmbeddingFunction:
    """Custom embedding function using Ollama"""

    def __init__(self, model: str = DEFAULT_EMBED_MODEL):
        self.model = model
        logger.info(f"Initialized Ollama embedding function with model: {model}")

    def __call__(self, input: list[str]) -> list[list[float]]:
        """Generate embeddings for a list of texts"""
        embeddings: list[list[float]] = []
        for text in input:
            try:
                emb = ollama.embeddings(
                    model=self.model,
                    prompt=text
                )["embedding"]
                embeddings.append(emb)
            except Exception as e:
                logger.error(f"Failed to generate embedding for text: {e}")
                raise
        return embeddings

    def embed_query(self, input: Union[str, list[str]]) -> list[list[float]]:
        """Generate embedding for a single query (supports string or list)"""
        if isinstance(input, list):
            if not input:
                raise ValueError("Empty query input for embedding")
            text = input[0]
        else:
            text = input

        try:
            emb = ollama.embeddings(
                model=self.model,
                prompt=text
            )["embedding"]
            return [emb]
        except Exception as e:
            logger.error(f"Failed to generate query embedding: {e}")
            raise

    def name(self) -> str:
        """Return the name of the embedding function"""
        return f"ollama:{self.model}"


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Calculate cosine similarity between two vectors"""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return dot / (norm_a * norm_b)


# Initialize Chroma client
try:
    client = chromadb.PersistentClient(
        path=str(CHROMA_PATH),
        settings=Settings(anonymized_telemetry=False)
    )
    logger.info(f"Initialized ChromaDB client at: {CHROMA_PATH}")
except Exception as e:
    logger.error(f"Failed to initialize ChromaDB client: {e}")
    raise

# Initialize embedding function
embedding_fn = OllamaEmbeddingFunction()

# Initialize collections
rules_collection = client.get_or_create_collection(
    name="nl_sql_rules",
    embedding_function=embedding_fn
)

intent_collection = client.get_or_create_collection(
    name="intent_definitions",
    embedding_function=embedding_fn
)

comparison_collection = client.get_or_create_collection(
    name="comparison_types",
    embedding_function=embedding_fn
)

portfolio_guidelines_collection = client.get_or_create_collection(
    name="portfolio_guidelines",
    embedding_function=embedding_fn
)


def add_rule(rule_id: str, intent: str, content: str) -> None:
    """Add a rule to the rules collection"""
    try:
        rules_collection.add(
            ids=[rule_id],
            documents=[content],
            metadatas=[{"intent": intent}]
        )
        logger.debug(f"Added rule: {rule_id} for intent: {intent}")
    except Exception as e:
        logger.error(f"Failed to add rule {rule_id}: {e}")
        raise


def resolve_comparison_type(question: str) -> str:
    """
    Resolve the comparison type from a question

    Args:
        question: User question

    Returns:
        Comparison type (sector_comparison, size_comparison, etc.)
    """
    try:
        query_embedding = embedding_fn.embed_query(question)[0]

        # Get all embeddings from comparison collection
        result = comparison_collection.get(
            include=["embeddings", "metadatas"]
        )

        embeddings = result.get("embeddings")
        metadatas = result.get("metadatas")

        # Validate results
        if (
            embeddings is None
            or metadatas is None
            or len(embeddings) == 0
            or len(metadatas) == 0
        ):
            logger.warning("No comparison types found, defaulting to sector_comparison")
            return "sector_comparison"

        # Find best match using cosine similarity
        best_type = None
        best_score = -1.0

        for emb, meta in zip(embeddings, metadatas):
            score = cosine_similarity(query_embedding, emb)
            if score > best_score:
                best_score = score
                best_type = meta["comparison_type"]

        # Check if score meets threshold
        if best_score < SIMILARITY_THRESHOLD:
            logger.debug(f"Best match score {best_score:.3f} below threshold, using default")
            return "sector_comparison"

        logger.debug(f"Resolved comparison type: {best_type} (score: {best_score:.3f})")
        return best_type

    except Exception as e:
        logger.error(f"Error resolving comparison type: {e}")
        return "sector_comparison"


def get_rule_for_intent(intent: str) -> dict:
    """
    Get the SQL generation rule for a given intent

    Args:
        intent: Intent name

    Returns:
        Dictionary with intent, category, and rule

    Raises:
        ValueError: If no rule found for intent
    """
    try:
        results = rules_collection.query(
            query_texts=[intent],
            n_results=1,
            where={"intent": intent}
        )

        if not results["documents"] or not results["documents"][0]:
            raise ValueError(f"No rule found for intent: {intent}")

        rule_text = results["documents"][0][0]
        logger.debug(f"Retrieved rule for intent: {intent}")

        return {
            "intent": intent,
            "category": intent,
            "rule": rule_text
        }

    except ValueError:
        raise
    except Exception as e:
        logger.error(f"Error retrieving rule for intent {intent}: {e}")
        raise ValueError(f"Failed to retrieve rule for intent: {intent}") from e


def retrieve_portfolio_guideline(
    question: str,
    max_distance: float = 300.0
) -> Optional[dict]:
    """
    Retrieve portfolio guideline matching the question

    Args:
        question: User question
        max_distance: Maximum embedding distance for match

    Returns:
        Dictionary with distance and metadata, or None if no match
    """
    try:
        result = portfolio_guidelines_collection.query(
            query_texts=[question],
            n_results=1,
            include=["distances", "metadatas"]
        )

        # Check if results exist
        if not result["metadatas"] or not result["metadatas"][0]:
            logger.debug("No portfolio guidelines found")
            return None

        distance = result["distances"][0][0]
        metadata = result["metadatas"][0][0]

        # Check distance threshold
        if distance > max_distance:
            logger.debug(f"Guideline distance {distance:.1f} exceeds max {max_distance}")
            return None

        logger.info(f"Retrieved guideline (distance: {distance:.1f})")
        return {
            "distance": distance,
            "metadata": metadata
        }

    except Exception as e:
        logger.error(f"Error retrieving portfolio guideline: {e}")
        return None


def add_intent(intent: str, description: str) -> None:
    """Add an intent definition to the collection"""
    try:
        intent_collection.add(
            ids=[f"{intent}_{uuid.uuid4()}"],
            documents=[description],
            metadatas=[{"intent": intent}]
        )
        logger.debug(f"Added intent: {intent}")
    except Exception as e:
        logger.error(f"Failed to add intent {intent}: {e}")
        raise


def resolve_intent(question: str) -> dict:
    """
    Resolve the intent from a user question using semantic search

    Args:
        question: User question

    Returns:
        Dictionary with intent and needs_sql flag
    """
    try:
        query_embedding = embedding_fn.embed_query(question)[0]

        # Query intent collection for top matches
        result = intent_collection.query(
            query_texts=[question],
            n_results=3,
            include=["embeddings", "metadatas"]
        )

        # Extract embeddings and metadata
        # Chroma returns {"embeddings": [[emb1, emb2, ...]], "metadatas": [[meta1, meta2, ...]]}
        # We need to access the first (and only) result set
        embeddings = result.get("embeddings", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]

        logger.debug(f"Found {len(metadatas)} intent candidates")

        # Validate we have results
        if not embeddings or not metadatas:
            logger.warning("No intent matches found, defaulting to chat")
            return {"intent": "chat", "needs_sql": False}

        # Find best match using cosine similarity
        best_intent = None
        best_score = -1.0

        for emb, meta in zip(embeddings, metadatas):
            score = cosine_similarity(query_embedding, emb)
            if score > best_score:
                best_score = score
                best_intent = meta["intent"]

        logger.debug(f"Best intent: {best_intent} (score: {best_score:.3f})")

        # Check if score meets threshold
        if best_score < SIMILARITY_THRESHOLD:
            logger.info(f"Intent score {best_score:.3f} below threshold, using chat fallback")
            return {"intent": "chat", "needs_sql": False}

        # Determine if SQL is needed for this intent
        sql_intents = {
            "comparison",
            "sector_comparison",
            "size_comparison",
            "score_trend",
            "score_reasons",
        }

        needs_sql = best_intent in sql_intents

        logger.info(f"Resolved intent: {best_intent} (needs_sql: {needs_sql})")

        return {
            "intent": best_intent,
            "needs_sql": needs_sql
        }

    except Exception as e:
        logger.error(f"Error resolving intent: {e}")
        # Safe fallback
        return {"intent": "chat", "needs_sql": False}


def debug_counts() -> dict:
    """Get counts of items in each collection"""
    try:
        return {
            "rules": rules_collection.count(),
            "intents": intent_collection.count(),
            "comparisons": comparison_collection.count(),
            "guidelines": portfolio_guidelines_collection.count()
        }
    except Exception as e:
        logger.error(f"Error getting collection counts: {e}")
        return {}