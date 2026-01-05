import re
import json
from pathlib import Path
from typing import Set, List
import logging
import sqlparse
from sqlparse.sql import IdentifierList, Identifier, Token, Function
from sqlparse.tokens import Keyword, DML, DDL

logger = logging.getLogger(__name__)

ALLOWED_TABLES_PATH = Path(__file__).parent.parent / "allowed_tables.json"
ALLOWED_PROCEDURES_PATH = Path(__file__).parent.parent / "allowed_procedures.json"


def _load_allowed_tables() -> Set[str]:
    """Load allowed tables from configuration"""
    try:
        with open(ALLOWED_TABLES_PATH) as f:
            data = json.load(f)
            tables = set()
            for category in data.values():
                tables.update(t.lower() for t in category)
            return tables
    except Exception as e:
        logger.error(f"Failed to load allowed tables: {e}")
        return set()


def _load_allowed_procedures() -> Set[str]:
    """Load allowed procedures from configuration"""
    try:
        with open(ALLOWED_PROCEDURES_PATH) as f:
            data = json.load(f)
            return set(p.lower() for p in data.get("procedures", []))
    except Exception as e:
        logger.error(f"Failed to load allowed procedures: {e}")
        return set()


ALLOWED_TABLES = _load_allowed_tables()
ALLOWED_PROCEDURES = _load_allowed_procedures()

# Dangerous keywords that should never appear in queries
DANGEROUS_KEYWORDS = {
    "drop", "truncate", "delete", "insert", "update",
    "alter", "create", "grant", "revoke", "execute",
    "xp_cmdshell", "sp_executesql", "into outfile",
    "load_file", "bulk insert", "openrowset"
}

# Suspicious patterns that may indicate SQL injection attempts
SUSPICIOUS_PATTERNS = [
    r";\s*--",                    # Comment after semicolon
    r"--\s*$",                    # End-of-line comment
    r"/\*.*\*/",                 # Block comment
    r"union\s+select",           # UNION-based injection
    r"or\s+1\s*=\s*1",         # Boolean injection
    r";\s*(drop|insert|update|delete)",  # Stacked queries
    r"benchmark\s*\(",          # Time-based injection
    r"sleep\s*\(",              # Time-based injection
    r"waitfor\s+delay",          # SQL Server time delay
    r"convert\s*\(.*char",      # Type conversion tricks
]


class SQLValidationError(ValueError):
    """Raised when SQL validation fails"""
    pass


def validate_sql(sql: str, allow_exec: bool = False) -> None:
    """
    Validate SQL query for security issues using sqlparse

    Args:
        sql: SQL query to validate
        allow_exec: Whether to allow EXEC statements

    Raises:
        SQLValidationError: If validation fails
    """
    if not sql or not isinstance(sql, str):
        raise SQLValidationError("SQL query must be a non-empty string")

    sql_lower = sql.lower().strip()

    # Check query type
    valid_starts = ("select", "with", "exec") if allow_exec else ("select", "with")
    if not sql_lower.startswith(valid_starts):
        raise SQLValidationError(
            f"Only {', '.join(valid_starts).upper()} queries are allowed"
        )

    # Run security checks
    _check_dangerous_keywords(sql_lower)
    _check_suspicious_patterns(sql_lower)
    _validate_table_access(sql, allow_exec)

    if allow_exec and sql_lower.startswith("exec"):
        _validate_procedure_call(sql_lower)

    logger.debug(f"SQL validation passed: {sql[:100]}...")


def _check_dangerous_keywords(sql: str) -> None:
    """Check for dangerous SQL keywords"""
    words = re.findall(r'\b\w+\b', sql)
    found_dangerous = [w for w in words if w in DANGEROUS_KEYWORDS]

    if found_dangerous:
        raise SQLValidationError(
            f"Dangerous SQL keywords detected: {', '.join(found_dangerous)}"
        )


def _check_suspicious_patterns(sql: str) -> None:
    """Check for suspicious SQL injection patterns"""
    for pattern in SUSPICIOUS_PATTERNS:
        if re.search(pattern, sql, re.IGNORECASE):
            raise SQLValidationError(f"Suspicious SQL pattern detected")


def _extract_table_identifiers(token) -> List[str]:
    """
    Recursively extract table names from a token

    Args:
        token: sqlparse token

    Returns:
        List of table names
    """
    tables = []

    if isinstance(token, IdentifierList):
        # Multiple identifiers (e.g., FROM table1, table2)
        for identifier in token.get_identifiers():
            table_name = _get_table_name(identifier)
            if table_name:
                tables.append(table_name)
    elif isinstance(token, Identifier):
        # Single identifier
        table_name = _get_table_name(token)
        if table_name:
            tables.append(table_name)
    elif hasattr(token, 'tokens'):
        # Recursively process sub-tokens
        for sub_token in token.tokens:
            tables.extend(_extract_table_identifiers(sub_token))

    return tables


def _get_table_name(identifier) -> str:
    """
    Extract table name from an identifier, handling schema prefixes

    Args:
        identifier: sqlparse Identifier object

    Returns:
        Table name (without schema prefix)
    """
    if isinstance(identifier, Identifier):
        # Handle aliases: "table_name AS alias" -> extract real name
        real_name = identifier.get_real_name()
        if real_name:
            # Handle schema.table format (e.g., dbo.Users -> Users)
            if '.' in real_name:
                return real_name.split('.')[-1].lower()
            return real_name.lower()

    # Fallback to token value
    name = str(identifier).strip()
    if '.' in name:
        return name.split('.')[-1].lower()
    return name.lower()


def _extract_cte_names(parsed) -> Set[str]:
    """
    Extract CTE (Common Table Expression) names from parsed SQL

    Args:
        parsed: sqlparse parsed statement

    Returns:
        Set of CTE names
    """
    cte_names = set()

    # CTEs start with WITH keyword
    in_cte_section = False
    expect_cte_name = False

    for token in parsed.tokens:
        # Skip whitespace and comments
        if token.is_whitespace or token.ttype in (sqlparse.tokens.Comment.Single, 
                                                    sqlparse.tokens.Comment.Multiline):
            continue

        # Check for WITH keyword
        if token.ttype is Keyword and token.value.upper() == 'WITH':
            in_cte_section = True
            expect_cte_name = True
            continue

        # In CTE section, extract names before AS
        if in_cte_section:
            if expect_cte_name and isinstance(token, Identifier):
                cte_name = token.get_name()
                if cte_name:
                    cte_names.add(cte_name.lower())
                expect_cte_name = False
            elif token.ttype is Keyword and token.value.upper() == 'AS':
                # After AS comes the subquery
                continue
            elif token.value == ',':
                # Multiple CTEs separated by commas
                expect_cte_name = True
            elif token.ttype is Keyword and token.value.upper() == 'SELECT':
                # Main SELECT starts, CTE section ends
                in_cte_section = False
                break

    return cte_names


def _validate_table_access(sql: str, allow_exec: bool) -> None:
    """
    Validate that only allowed tables are accessed using sqlparse

    Args:
        sql: SQL query string
        allow_exec: Whether EXEC statements are allowed

    Raises:
        SQLValidationError: If unauthorized tables are accessed
    """
    if allow_exec and sql.lower().strip().startswith("exec"):
        # Skip table validation for stored procedures
        return

    try:
        # Parse SQL
        parsed = sqlparse.parse(sql)[0]

        # Extract CTE names first
        cte_names = _extract_cte_names(parsed)
        logger.debug(f"Found CTEs: {cte_names}")

        # Extract all table references
        tables_in_query = set()
        from_seen = False

        for token in parsed.tokens:
            # Skip whitespace and comments
            if token.is_whitespace:
                continue

            # Check for FROM or JOIN keywords
            if token.ttype is Keyword:
                keyword_upper = token.value.upper()
                if keyword_upper in ('FROM', 'JOIN', 'INNER JOIN', 'LEFT JOIN', 
                                    'RIGHT JOIN', 'FULL JOIN', 'CROSS JOIN'):
                    from_seen = True
                    continue

            # Extract table names after FROM/JOIN
            if from_seen:
                extracted = _extract_table_identifiers(token)
                tables_in_query.update(t.lower() for t in extracted)
                from_seen = False

        logger.debug(f"All tables found: {tables_in_query}")

        # Remove CTE names from validation (they're not real tables)
        tables_to_validate = tables_in_query - cte_names

        # Check against allowlist
        unauthorized_tables = tables_to_validate - ALLOWED_TABLES

        if unauthorized_tables:
            logger.warning(f"Tables not in allowlist: {unauthorized_tables}")
            logger.debug(f"CTE names (skipped): {cte_names}")
            raise SQLValidationError(
                f"Unauthorized table access: {', '.join(sorted(unauthorized_tables))}"
            )

        if not tables_to_validate:
            logger.info("Query uses only CTEs/subqueries, no base table validation needed")

    except SQLValidationError:
        raise
    except Exception as e:
        logger.error(f"Failed to parse SQL for table validation: {e}")
        # Conservative approach: reject queries we can't parse
        raise SQLValidationError(f"Unable to validate SQL query structure: {e}")


def _validate_procedure_call(sql: str) -> None:
    """
    Validate stored procedure calls

    Args:
        sql: SQL query string

    Raises:
        SQLValidationError: If unauthorized procedure is called
    """
    # Use regex for procedure name extraction (simpler than parsing EXEC)
    proc_match = re.search(r'exec(?:ute)?\s+([a-z0-9_.]+)', sql, re.IGNORECASE)

    if not proc_match:
        raise SQLValidationError("Could not parse procedure name")

    proc_name = proc_match.group(1).lower()

    # Handle schema.procedure format (e.g., dbo.GetUserData -> getuserdata)
    if '.' in proc_name:
        proc_name = proc_name.split('.')[-1]

    if proc_name not in ALLOWED_PROCEDURES:
        raise SQLValidationError(f"Unauthorized procedure: {proc_name}")

    logger.debug(f"Validated procedure call: {proc_name}")


def sanitize_user_input(value: str, max_length: int = 255) -> str:
    """
    Sanitize user input for SQL LIKE patterns

    Args:
        value: User input string
        max_length: Maximum allowed length

    Returns:
        Sanitized string

    Raises:
        TypeError: If value is not a string
    """
    if not isinstance(value, str):
        raise TypeError("Value must be a string")

    # Remove dangerous characters
    dangerous_chars = ["'", '"', ";", "--", "/*", "*/", "\\"]
    sanitized = value

    for char in dangerous_chars:
        sanitized = sanitized.replace(char, "")

    # Truncate if too long
    if len(sanitized) > max_length:
        sanitized = sanitized[:max_length]

    return sanitized.strip()