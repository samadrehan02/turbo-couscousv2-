from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Optional, List, Dict, Any
import re


class QueryRequest(BaseModel):
    """
    Request model for natural language query endpoint

    Validates user input to prevent SQL injection and ensure data quality
    """

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "question": "How does my cybersecurity score compare to my sector?",
                    "user_id": 12345
                }
            ]
        }
    )

    question: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Natural language question from user"
    )

    user_id: int = Field(
        ...,
        gt=0,
        le=2147483647,  # Max INT in SQL Server
        description="Unique identifier for the user"
    )

    @field_validator("question")
    @classmethod
    def validate_question(cls, v: str) -> str:
        """
        Validate question content to prevent direct SQL injection attempts

        Args:
            v: Question string

        Returns:
            Validated question

        Raises:
            ValueError: If question contains dangerous patterns
        """
        # Strip whitespace
        v = v.strip()

        # Check minimum length after stripping
        if len(v) == 0:
            raise ValueError("Question cannot be empty")

        # Prevent direct SQL command attempts
        dangerous_starts = (
            "select", "insert", "update", "delete", "drop",
            "create", "alter", "truncate", "exec", "execute",
            "grant", "revoke", "merge", "call", "declare"
        )

        stripped_lower = v.lower()
        if stripped_lower.startswith(dangerous_starts):
            raise ValueError(
                "Direct SQL commands are not allowed. "
                "Please ask your question in natural language."
            )

        # Check for suspicious SQL injection patterns
        suspicious_patterns = [
            r"';\s*(drop|delete|insert|update|exec)",  # Statement termination
            r"\b(union|intersect|except)\s+(all\s+)?select\b",  # Set operations
            r"\b(exec|execute)\s*\(",  # EXEC function
            r"\bxp_cmdshell\b",  # Command execution
            r"--;.*$",  # Comment with content after
            r"/\*.*\*/.*\b(select|from|where)\b",  # Block comment with SQL
        ]

        for pattern in suspicious_patterns:
            if re.search(pattern, stripped_lower, re.IGNORECASE):
                raise ValueError(
                    "Your question contains patterns that cannot be processed. "
                    "Please rephrase in simpler terms."
                )

        # More nuanced special character check
        # Allow common punctuation: . , ! ? ' " but limit SQL-specific chars
        sql_specific_chars = sum(1 for c in v if c in ";\/*-<>=")
        if sql_specific_chars > 5:  # Max 5 SQL-specific special chars
            raise ValueError(
                "Question contains too many special characters. "
                "Please use plain language."
            )

        return v

    @field_validator("user_id")
    @classmethod
    def validate_user_id(cls, v: int) -> int:
        """
        Validate user_id is within acceptable range

        Args:
            v: User ID value

        Returns:
            Validated user_id
        """
        if v <= 0:
            raise ValueError("user_id must be a positive integer")

        if v > 2147483647:  # SQL Server INT max
            raise ValueError("user_id exceeds maximum allowed value")

        return v


class QueryResponse(BaseModel):
    """
    Response model for natural language query endpoint

    Contains query results, generated SQL, and explanations
    """

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "intent": "sector_comparison",
                    "sql": "EXEC GetSectorComparison @UserId = ?",
                    "rows": [
                        {"user_score": 82, "sector_avg": 75.5, "rank": 15}
                    ],
                    "explanation": "Your score is 6.5 points above the sector average."
                }
            ]
        }
    )

    intent: str = Field(
        default="",
        description="Classified intent of the user question"
    )

    sql: Optional[str] = Field(
        default=None,
        max_length=10000,
        description="Generated or template SQL query (if applicable)"
    )

    rows: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Query results as list of dictionaries"
    )

    explanation: Optional[str] = Field(
        default=None,
        max_length=5000,
        description="Natural language explanation of results"
    )

    message: Optional[str] = Field(
        default=None,
        max_length=5000,
        description="Informational message (for chat/guidelines)"
    )

    @field_validator("rows")
    @classmethod
    def validate_rows(cls, v: Optional[List[Dict[str, Any]]]) -> Optional[List[Dict[str, Any]]]:
        """
        Validate rows structure and size

        Args:
            v: List of row dictionaries

        Returns:
            Validated rows
        """
        if v is None:
            return v

        # Limit maximum number of rows
        max_rows = 1000
        if len(v) > max_rows:
            raise ValueError(f"Result set too large. Maximum {max_rows} rows allowed.")

        # Validate each row is a dictionary
        for i, row in enumerate(v):
            if not isinstance(row, dict):
                raise ValueError(f"Row {i} must be a dictionary")

        return v

    @field_validator("sql")
    @classmethod
    def validate_sql_response(cls, v: Optional[str]) -> Optional[str]:
        """
        Basic validation for SQL in response (already validated elsewhere)

        Args:
            v: SQL string

        Returns:
            Validated SQL
        """
        if v is None:
            return v

        # Ensure SQL doesn't contain unresolved placeholders
        if "{{" in v or "}}" in v:
            raise ValueError("SQL contains unresolved template placeholders")

        return v