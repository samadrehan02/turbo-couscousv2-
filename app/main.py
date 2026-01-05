from fastapi import FastAPI, HTTPException
import logging
import re

from app.schemas import QueryRequest, QueryResponse
from app.intent import classify_intent
from app.chat import chat_response
from app.chroma_store import (
    retrieve_portfolio_guideline,
    get_rule_for_intent
)
from app.sql_template_resolver import resolve_sql_template
from app.translate import translate_to_english
from app.sql_router import build_sql_for_intent
from app.sql_generator import generate_sql
from app.sql_guard import validate_sql
from app.client import execute_sql
from app.explainer import explain
from app.db import SCHEMA_TEXT
from app.entity_extractor import extract_company_name
from app.sector_extractor import extract_sector_name

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(title="NL to SQL Service")


def count_placeholders(sql: str) -> int:
    """Count the number of parameter placeholders in SQL"""
    return sql.count("?")


def has_unresolved_placeholders(sql: str) -> bool:
    """Check for template placeholders that weren't resolved"""
    # Check for template syntax
    if "{{" in sql or "}}" in sql:
        return True
    # Check for angle bracket placeholders
    if re.search(r'<\w+>', sql):
        return True
    # Check for suspicious NULL placeholders
    if re.search(r'\b(None|<?>)\b', sql):
        return True
    return False


@app.get("/health")
def health():
    """Health check endpoint"""
    return {"status": "ok"}


@app.post("/query", response_model=QueryResponse)
def query(req: QueryRequest):
    """
    Deterministic routing pipeline:
    1. Intent classification
    2. Hard analytic intent (comparison / sector comparison)
    3. Portfolio guideline routing (Chroma)
    4. Chat fallback
    5. NL→SQL fallback (SELECT only)
    """

    # --- Normalize language ---
    try:
        normalized_question = translate_to_english(req.question)
        logger.debug(f"Normalized question: {normalized_question}")
    except Exception as e:
        logger.error(f"Translation failed: {e}")
        normalized_question = req.question

    # --- Intent classification ---
    try:
        intent_data = classify_intent(normalized_question)
        intent = intent_data.get("intent")
        logger.info(f"Intent classified: {intent}")
        logger.debug(f"Intent data: {intent_data}")
    except Exception as e:
        logger.error(f"Intent classification failed: {e}")
        return QueryResponse(
            intent="error",
            message="Unable to process your question. Please try again."
        )

    # --- Extract entities ---
    try:
        company_name = extract_company_name(req.question)
        sector_name = extract_sector_name(req.question)
        logger.debug(f"Extracted entities - Company: {company_name}, Sector: {sector_name}")
    except Exception as e:
        logger.warning(f"Entity extraction failed: {e}")
        company_name = None
        sector_name = None

    # --- Hard comparison path ---
    if intent in {"sector_comparison", "comparison", "size_comparison"}:
        try:
            stmt = build_sql_for_intent(intent, user_id=req.user_id)
            sql = stmt["sql"]
            params = stmt["params"]

            # Validate SQL before execution
            validate_sql(sql, allow_exec=True)

            # Execute with parameters
            if params:
                rows = execute_sql(sql, params)
            else:
                rows = execute_sql(sql)

            explanation = explain(normalized_question, rows)

            return QueryResponse(
                intent=intent,
                sql=sql,
                rows=rows,
                explanation=explanation
            )
        except Exception as e:
            logger.error(f"Comparison query failed: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to execute comparison query: {str(e)}"
            )

    # --- Portfolio guideline routing ---
    try:
        guideline_result = retrieve_portfolio_guideline(normalized_question)
    except Exception as e:
        logger.error(f"Guideline retrieval failed: {e}")
        guideline_result = None

    if guideline_result:
        guideline = guideline_result["metadata"]
        sql_template = (guideline.get("sql_template") or "").strip()

        # If no SQL template, return explanation only
        if not sql_template:
            return QueryResponse(
                intent=guideline.get("category", "guideline"),
                message=guideline.get("explanation", "")
            )

        try:
            # Resolve SQL template with parameters
            sql, params = resolve_sql_template(
                sql_template,
                insurer_id=req.user_id,
                company_name=company_name,
                sector_name=sector_name
            )

            # Validate before execution
            validate_sql(sql, allow_exec=True)

            # Execute with resolved parameters
            if params:
                rows = execute_sql(sql, params)
            else:
                rows = execute_sql(sql)

            return QueryResponse(
                intent=guideline.get("category", "guideline"),
                sql=sql,
                rows=rows,
                explanation=guideline.get("explanation", "")
            )
        except Exception as e:
            logger.error(f"Guideline SQL execution failed: {e}")
            # Return explanation even if SQL fails
            return QueryResponse(
                intent=guideline.get("category", "guideline"),
                message=guideline.get("explanation", ""),
                sql=sql_template
            )

    # --- Chat fallback ---
    if not intent_data.get("needs_sql", False):
        try:
            message = chat_response(req.question)
            return QueryResponse(
                intent="chat",
                message=message
            )
        except Exception as e:
            logger.error(f"Chat response failed: {e}")
            return QueryResponse(
                intent="chat",
                message="I'm here to help! Could you please rephrase your question?"
            )

    # --- NL → SQL fallback ---
    try:
        # Get rule for intent
        try:
            rule = get_rule_for_intent(intent)
        except ValueError as e:
            logger.error(f"No rule found for intent '{intent}': {e}")
            # Fallback to chat if no rule exists
            return QueryResponse(
                intent="chat",
                message=chat_response(req.question)
            )

        # Generate SQL from natural language
        sql = generate_sql(
            question=normalized_question,
            intent=rule["category"],
            rule=rule["rule"],
            schema=SCHEMA_TEXT
        )

        logger.debug(f"Generated SQL: {sql}")

        # Check for unresolved placeholders
        if has_unresolved_placeholders(sql):
            logger.error(f"Generated SQL contains unresolved placeholders: {sql}")
            raise HTTPException(
                status_code=400,
                detail="Generated SQL contains unresolved placeholders. Please rephrase your question."
            )

        # Check for stored procedures (not allowed in generated SQL)
        if sql.strip().lower().startswith("exec"):
            logger.warning("Generated SQL attempted to use stored procedure")
            raise HTTPException(
                status_code=400,
                detail="Stored procedures are not allowed in generated SQL"
            )

        # Validate SQL security
        validate_sql(sql, allow_exec=False)

        # Check for unexpected placeholders
        placeholder_count = count_placeholders(sql)
        if placeholder_count > 0:
            logger.error(f"Generated SQL has {placeholder_count} unexpected placeholders")
            raise HTTPException(
                status_code=400,
                detail="Generated SQL contains unexpected placeholders. Cannot execute safely."
            )

        # Execute SQL (no parameters expected from LLM-generated SQL)
        rows = execute_sql(sql)

        # Generate explanation
        explanation = explain(normalized_question, rows)

        return QueryResponse(
            intent=rule["category"],
            sql=sql,
            rows=rows,
            explanation=explanation
        )

    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        logger.error(f"NL to SQL generation failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate SQL query: {str(e)}"
        )


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler for unhandled errors"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return {
        "detail": "An unexpected error occurred. Please try again or contact support.",
        "error_type": type(exc).__name__
    }