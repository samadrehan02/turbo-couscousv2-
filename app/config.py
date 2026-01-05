"""
Centralized configuration for NL-to-SQL service

This module contains all configurable parameters for the application,
loaded from environment variables with sensible defaults.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

APP_NAME = os.getenv("APP_NAME", "NL to SQL Service")
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
DEBUG_MODE = os.getenv("DEBUG_MODE", "false").lower() == "true"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

DB_DRIVER = os.getenv("DB_DRIVER", "ODBC Driver 18 for SQL Server")
DB_SERVER = os.getenv("DB_SERVER", "localhost,1433")
DB_NAME = os.getenv("DB_NAME", "AdminCompany")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_TRUST_CERTIFICATE = os.getenv("DB_TRUST_CERTIFICATE", "yes")

# Connection pool settings
DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "5"))
MAX_QUERY_TIMEOUT_SECONDS = int(os.getenv("MAX_QUERY_TIMEOUT_SECONDS", "30"))
MAX_SQL_RESULTS = int(os.getenv("MAX_SQL_RESULTS", "1000"))

# Chat model (Ollama)
CHAT_MODEL = os.getenv("CHAT_MODEL", "dolphin3:8b")
CHAT_TEMPERATURE = float(os.getenv("CHAT_TEMPERATURE", "0.7"))

# Embedding model (Ollama)
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")

# SQL generation model
SQL_GEN_MODEL = os.getenv("SQL_GEN_MODEL", "dolphin3:8b")
SQL_GEN_TEMPERATURE = float(os.getenv("SQL_GEN_TEMPERATURE", "0.1"))

CHROMA_PATH = Path(__file__).parent.parent / "chroma_db"
CHROMA_PERSIST = os.getenv("CHROMA_PERSIST", "true").lower() == "true"

# Collection names
RULES_COLLECTION = "nl_sql_rules"
INTENT_COLLECTION = "intent_definitions"
COMPARISON_COLLECTION = "comparison_types"
GUIDELINES_COLLECTION = "portfolio_guidelines"

# Similarity thresholds (cosine similarity)
SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.4"))
GUIDELINE_MAX_DISTANCE = float(os.getenv("GUIDELINE_MAX_DISTANCE", "300.0"))

# Number of results to retrieve
INTENT_SEARCH_RESULTS = int(os.getenv("INTENT_SEARCH_RESULTS", "3"))

# Paths to allowlists
ALLOWED_TABLES_PATH = Path(__file__).parent.parent / "allowed_tables.json"
ALLOWED_PROCEDURES_PATH = Path(__file__).parent.parent / "allowed_procedures.json"

# SQL security settings
ALLOW_STORED_PROCEDURES = os.getenv("ALLOW_STORED_PROCEDURES", "true").lower() == "true"
MAX_SQL_LENGTH = int(os.getenv("MAX_SQL_LENGTH", "10000"))

# Rate limiting
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "false").lower() == "true"
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "60"))

# Request validation
MAX_QUESTION_LENGTH = int(os.getenv("MAX_QUESTION_LENGTH", "2000"))
MAX_USER_ID = 2147483647  # SQL Server INT max

# Response limits
MAX_RESPONSE_ROWS = int(os.getenv("MAX_RESPONSE_ROWS", "1000"))
MAX_EXPLANATION_LENGTH = int(os.getenv("MAX_EXPLANATION_LENGTH", "5000"))

DEFAULT_LANGUAGE = os.getenv("DEFAULT_LANGUAGE", "en")
SUPPORTED_LANGUAGES = os.getenv("SUPPORTED_LANGUAGES", "en,de").split(",")

LOG_FORMAT = os.getenv(
    "LOG_FORMAT",
    "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
LOG_DATE_FORMAT = os.getenv("LOG_DATE_FORMAT", "%Y-%m-%d %H:%M:%S")
LOG_FILE = os.getenv("LOG_FILE")  # Optional log file path

def validate_config():
    """
    Validate required configuration parameters

    Raises:
        ValueError: If required configuration is missing or invalid
    """
    errors = []

    # Check required database credentials
    if not DB_USER:
        errors.append("DB_USER environment variable is required")
    if not DB_PASSWORD:
        errors.append("DB_PASSWORD environment variable is required")

    # Validate numeric ranges
    if DB_POOL_SIZE < 1:
        errors.append(f"DB_POOL_SIZE must be >= 1, got {DB_POOL_SIZE}")
    if MAX_QUERY_TIMEOUT_SECONDS < 1:
        errors.append(f"MAX_QUERY_TIMEOUT_SECONDS must be >= 1, got {MAX_QUERY_TIMEOUT_SECONDS}")
    if SIMILARITY_THRESHOLD < 0 or SIMILARITY_THRESHOLD > 1:
        errors.append(f"SIMILARITY_THRESHOLD must be between 0 and 1, got {SIMILARITY_THRESHOLD}")

    # Check file paths exist
    if not ALLOWED_TABLES_PATH.exists():
        errors.append(f"allowed_tables.json not found at {ALLOWED_TABLES_PATH}")
    if not ALLOWED_PROCEDURES_PATH.exists():
        errors.append(f"allowed_procedures.json not found at {ALLOWED_PROCEDURES_PATH}")

    if errors:
        raise ValueError(f"Configuration validation failed:\n" + "\n".join(f"  - {e}" for e in errors))

# Validate configuration on import
try:
    validate_config()
except ValueError as e:
    import logging
    logger = logging.getLogger(__name__)
    logger.error(f"Configuration validation failed: {e}")
    raise

def get_connection_string() -> str:
    """
    Build database connection string from configuration

    Returns:
        ODBC connection string
    """
    return (
        f"Driver={{{DB_DRIVER}}};"
        f"Server={DB_SERVER};"
        f"Database={DB_NAME};"
        f"UID={DB_USER};"
        f"PWD={DB_PASSWORD};"
        f"TrustServerCertificate={DB_TRUST_CERTIFICATE};"
    )


def get_logging_config() -> dict:
    """
    Get logging configuration dictionary

    Returns:
        Dictionary compatible with logging.basicConfig()
    """
    config = {
        "level": LOG_LEVEL,
        "format": LOG_FORMAT,
        "datefmt": LOG_DATE_FORMAT,
    }

    if LOG_FILE:
        config["filename"] = LOG_FILE
        config["filemode"] = "a"

    return config