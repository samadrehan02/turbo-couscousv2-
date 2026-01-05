import pyodbc
import os
from dotenv import load_dotenv
from typing import List, Dict, Any, Optional
from contextlib import contextmanager
import logging
import threading
import atexit

load_dotenv()

logger = logging.getLogger(__name__)


class DatabaseConfig:
    """Centralized database configuration from environment variables"""

    def __init__(self):
        self.driver = os.getenv("DB_DRIVER", "ODBC Driver 18 for SQL Server")
        self.server = os.getenv("DB_SERVER", "localhost,1433")
        self.database = os.getenv("DB_NAME", "AdminCompany")
        self.user = os.getenv("DB_USER")
        self.password = os.getenv("DB_PASSWORD")
        self.trust_certificate = os.getenv("DB_TRUST_CERTIFICATE", "yes")
        self.timeout = int(os.getenv("MAX_QUERY_TIMEOUT_SECONDS", "30"))

        if not self.user or not self.password:
            raise ValueError("DB_USER and DB_PASSWORD must be set in environment")

    @property
    def connection_string(self) -> str:
        return (
            f"Driver={{{self.driver}}};"
            f"Server={self.server};"
            f"Database={self.database};"
            f"UID={self.user};"
            f"PWD={self.password};"
            f"TrustServerCertificate={self.trust_certificate};"
        )


class ConnectionPool:
    """Simple connection pool for SQL Server"""

    def __init__(self, config: DatabaseConfig, pool_size: int = 5):
        self.config = config
        self.pool_size = pool_size
        self._pool: List[pyodbc.Connection] = []
        self._lock = threading.Lock()
        self._initialize_pool()

    def _initialize_pool(self):
        """Create initial connection pool"""
        for _ in range(self.pool_size):
            try:
                conn = pyodbc.connect(
                    self.config.connection_string,
                    timeout=self.config.timeout
                )
                self._pool.append(conn)
            except pyodbc.Error as e:
                logger.error(f"Failed to initialize connection pool: {e}")
                raise

    @contextmanager
    def get_connection(self):
        """Get a connection from the pool"""
        conn = None
        try:
            with self._lock:
                if self._pool:
                    conn = self._pool.pop()
                else:
                    # Pool exhausted, create temporary connection
                    logger.warning("Connection pool exhausted, creating temporary connection")
                    conn = pyodbc.connect(
                        self.config.connection_string,
                        timeout=self.config.timeout
                    )
            yield conn
        except Exception as e:
            logger.error(f"Database connection error: {e}")
            raise
        finally:
            if conn:
                try:
                    with self._lock:
                        if len(self._pool) < self.pool_size:
                            self._pool.append(conn)
                        else:
                            conn.close()
                except Exception as e:
                    logger.error(f"Error returning connection to pool: {e}")

    def close_all(self):
        """Close all connections in the pool - MUST BE A METHOD"""
        logger.info("Closing all database connections...")
        with self._lock:
            closed_count = 0
            while self._pool:
                try:
                    conn = self._pool.pop()
                    conn.close()
                    closed_count += 1
                except Exception as e:
                    logger.error(f"Error closing connection: {e}")
            logger.info(f"Closed {closed_count} database connections")

    def __del__(self):
        """Cleanup on garbage collection"""
        try:
            self.close_all()
        except Exception as e:
            logger.error(f"Error in ConnectionPool cleanup: {e}")


# Global instances
_config = DatabaseConfig()
_pool = ConnectionPool(_config)


def execute_sql(
    sql: str, 
    params: Optional[List[Any]] = None,
    max_results: int = 1000
) -> List[Dict[str, Any]]:
    """
    Execute SQL query with security validations

    Args:
        sql: SQL query string
        params: Query parameters
        max_results: Maximum number of results to return

    Returns:
        List of dictionaries containing query results
    """
    if params is not None and not isinstance(params, (list, tuple)):
        raise TypeError("params must be a list or tuple")

    from app.sql_guard import validate_sql
    validate_sql(sql, allow_exec=sql.strip().lower().startswith("exec"))

    try:
        with _pool.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, params or [])

            if cursor.description is None:
                conn.commit()
                return []

            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchmany(max_results)

            if len(rows) >= max_results:
                logger.warning(f"Query hit max_results limit: {max_results}")

            return [dict(zip(columns, row)) for row in rows]

    except pyodbc.Error as e:
        logger.error(f"SQL execution failed: {e}\nQuery: {sql}\nParams: {params}")
        raise


# Register cleanup handler for graceful shutdown
atexit.register(_pool.close_all)
logger.info("Database connection pool initialized and cleanup registered")