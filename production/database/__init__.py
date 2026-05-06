"""
Database Module

Provides database connection management and schema initialization.
"""

import os
import logging
import asyncpg
import re

logger = logging.getLogger(__name__)


async def initialize_schema(pool: asyncpg.Pool) -> bool:
    """
    Initialize database schema from schema.sql file.

    Reads the schema.sql file and executes SQL statements one by one.
    Handles failures gracefully and logs detailed errors.
    Ensures core tables (customers, conversations, messages, tickets) are created.

    Args:
        pool: Connection pool

    Returns:
        True if core tables created, False if critical failure
    """
    try:
        # Read schema.sql
        schema_path = os.path.join(
            os.path.dirname(__file__),
            "schema.sql"
        )

        if not os.path.exists(schema_path):
            logger.error(f"Schema file not found: {schema_path}")
            return False

        with open(schema_path, "r") as f:
            schema_sql = f.read()

        # Parse SQL statements (remove comments, split by semicolon)
        statements = _parse_sql_statements(schema_sql)
        logger.info(f"Parsed {len(statements)} SQL statements from schema.sql")

        # Acquire connection
        conn = await pool.acquire()
        try:
            executed_count = 0
            skipped_count = 0
            failed_statements = []

            for i, statement in enumerate(statements, 1):
                try:
                    await conn.execute(statement)
                    executed_count += 1
                    logger.debug(f"✓ Statement {i}/{len(statements)} executed")

                except asyncpg.PostgresError as e:
                    error_str = str(e).lower()

                    # Skip "already exists" errors (expected on re-runs)
                    if "already exists" in error_str:
                        skipped_count += 1
                        logger.debug(f"⊘ Statement {i}: Already exists (skipped)")

                    # Skip "does not exist" errors (for optional features)
                    elif "does not exist" in error_str:
                        skipped_count += 1
                        logger.debug(f"⊘ Statement {i}: Does not exist (skipped)")

                    # Log but continue on other errors (indexes, constraints, etc.)
                    else:
                        failed_statements.append({
                            "index": i,
                            "error": str(e)[:100],
                            "statement": statement[:80]
                        })
                        logger.warning(f"⚠ Statement {i} failed: {str(e)[:80]}")

                except Exception as e:
                    failed_statements.append({
                        "index": i,
                        "error": str(e)[:100],
                        "statement": statement[:80]
                    })
                    logger.warning(f"⚠ Statement {i} failed: {str(e)[:80]}")

            # Verify core tables exist
            logger.info("Verifying core tables...")
            core_tables = ["customers", "conversations", "messages", "tickets"]
            tables_created = await _check_tables_exist(conn, core_tables)

            logger.info(f"Schema initialization: {executed_count} executed, {skipped_count} skipped, {len(failed_statements)} failed")

            if all(tables_created.values()):
                logger.info("✓ All core tables created successfully")
                return True
            else:
                missing = [t for t, exists in tables_created.items() if not exists]
                logger.error(f"✗ Missing core tables: {missing}")
                return False

        finally:
            await pool.release(conn)

    except Exception as e:
        logger.error(f"Failed to initialize database schema: {e}", exc_info=True)
        return False


def _parse_sql_statements(sql: str) -> list:
    """
    Parse SQL file into individual statements.

    Removes SQL comments and splits by semicolon.

    Args:
        sql: SQL file content

    Returns:
        List of SQL statements
    """
    # Remove line comments (-- comment)
    lines = []
    for line in sql.split('\n'):
        # Remove line comments
        if '--' in line:
            line = line[:line.index('--')]
        lines.append(line)

    sql = '\n'.join(lines)

    # Remove block comments (/* ... */)
    sql = re.sub(r'/\*.*?\*/', '', sql, flags=re.DOTALL)

    # Split by semicolon and clean
    statements = []
    for statement in sql.split(';'):
        statement = statement.strip()
        if statement:
            statements.append(statement)

    return statements


async def _check_tables_exist(conn: asyncpg.Connection, table_names: list) -> dict:
    """
    Check if specific tables exist in the database.

    Args:
        conn: Database connection
        table_names: List of table names to check

    Returns:
        Dict mapping table name to boolean (True if exists)
    """
    result = {}
    for table_name in table_names:
        try:
            exists = await conn.fetchval(
                """
                SELECT EXISTS (
                    SELECT 1 FROM information_schema.tables
                    WHERE table_schema = 'public'
                    AND table_name = $1
                )
                """,
                table_name
            )
            result[table_name] = exists
            status = "✓" if exists else "✗"
            logger.info(f"{status} Table '{table_name}' exists: {exists}")
        except Exception as e:
            logger.warning(f"Could not check table '{table_name}': {e}")
            result[table_name] = False

    return result
