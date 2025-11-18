"""Base Data Access Object - Provides common database operation patterns"""

from typing import Callable, Any, List, Optional
from melting.core.common.database import acquire_connection, release_connection
from melting.core.exceptions import SystemOperationException


class BaseDAO:
    """
    Base class for all DAOs with automatic connection management.

    Provides two core methods:
    - _execute_query: For single-query operations with automatic connection handling
    - _execute_in_transaction: For multi-operation atomic transactions

    All exceptions are automatically converted to SystemOperationException
    with proper logging of the original exception.
    """

    async def _execute_query(
        self,
        query_func: Callable,
        error_message: str = "Database operation failed"
    ) -> Any:
        """
        Execute a single query with automatic connection management.

        Args:
            query_func: Async function that takes a connection and returns result
            error_message: User-facing error message (generic, no internal details)

        Returns:
            Result from query_func

        Raises:
            SystemOperationException: If query fails (original exception logged)

        Example:
            async def query(conn):
                row = await conn.fetchrow("SELECT * FROM jobs WHERE id = $1", job_id)
                return Job(**dict(row)) if row else None

            return await self._execute_query(query, "Failed to fetch job")
        """
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                return await query_func(conn)
        except Exception as e:
            # Pass original exception to SystemOperationException for logging
            raise SystemOperationException(error_message, e)
        finally:
            await release_connection(managed_conn)

    async def _execute_in_transaction(
        self,
        transaction_func: Callable,
        error_message: str = "Transaction failed"
    ) -> Any:
        """
        Execute operations in a single atomic transaction.

        All SQL operations in transaction_func succeed together or fail together.
        If any operation raises an exception, the entire transaction is rolled back.

        Args:
            transaction_func: Async function that takes a connection and performs all operations
            error_message: User-facing error message (generic, no internal details)

        Returns:
            Result from transaction_func

        Raises:
            SystemOperationException: If transaction fails (original exception logged)

        Example:
            async def upsert_company(conn):
                # Check if company exists
                existing = await conn.fetchrow(
                    "SELECT id FROM companies WHERE LOWER(name) = LOWER($1) LIMIT 1",
                    company_name
                )

                # Update or insert based on result
                if existing:
                    await conn.execute(
                        "UPDATE companies SET domain = $2 WHERE id = $1",
                        existing["id"], domain
                    )
                    return existing["id"]
                else:
                    row = await conn.fetchrow(
                        "INSERT INTO companies (name, domain) VALUES ($1, $2) RETURNING id",
                        company_name, domain
                    )
                    return row["id"]

            company_id = await self._execute_in_transaction(
                upsert_company,
                error_message="Failed to upsert company"
            )
        """
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                async with conn.transaction():
                    return await transaction_func(conn)
        except Exception as e:
            # Pass original exception to SystemOperationException for logging
            raise SystemOperationException(error_message, e)
        finally:
            await release_connection(managed_conn)
