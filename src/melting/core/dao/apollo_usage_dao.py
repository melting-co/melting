"""
Apollo Usage DAO - Data access for Apollo API credit tracking
"""
from typing import Dict, Any, List, Optional
from datetime import datetime
from melting.core.dao.base_dao import BaseDAO
from melting.core.exceptions import SystemOperationException
from melting.core.common.jsonb_utils import dict_to_jsonb, jsonb_to_dict
from melting.core.common.datetime_utils import strptime_with_fallback


class ApolloUsageDAO(BaseDAO):
    """
    Data access object for Apollo API usage tracking.
    Handles credit consumption records for monitoring and quota enforcement.
    """

    async def get_monthly_usage(self, month: str) -> Dict[str, Any]:
        """
        Get total credits used for given month (all users combined).

        Args:
            month: Month in format 'YYYY-MM' (e.g., '2025-01')

        Returns:
            {
                "credits_used": int,
                "request_count": int,
                "month": str
            }
        """
        async def query(conn):
            # Convert month string to datetime
            month_date = strptime_with_fallback(f"{month}-01", "%Y-%m-%d")

            row = await conn.fetchrow("""
                SELECT
                    COALESCE(SUM(credits_used), 0) as credits_used,
                    COUNT(*) as request_count
                FROM apollo_usage
                WHERE DATE_TRUNC('month', created_at) = DATE_TRUNC('month', $1::timestamp)
            """, month_date)

            return {
                "credits_used": int(row['credits_used']),
                "request_count": int(row['request_count']),
                "month": month
            }

        return await self._execute_query(
            query,
            f"Failed to get monthly usage for {month}"
        )

    async def get_user_monthly_usage(self, user_id: str, month: str) -> Dict[str, Any]:
        """
        Get credits used by specific user for given month.

        Args:
            user_id: User ID
            month: Month in format 'YYYY-MM'

        Returns:
            {
                "credits_used": int,
                "request_count": int,
                "user_id": str,
                "month": str
            }
        """
        async def query(conn):
            # Convert month string to datetime
            month_date = strptime_with_fallback(f"{month}-01", "%Y-%m-%d")

            row = await conn.fetchrow("""
                SELECT
                    COALESCE(SUM(credits_used), 0) as credits_used,
                    COUNT(*) as request_count
                FROM apollo_usage
                WHERE user_id = $1::uuid
                  AND DATE_TRUNC('month', created_at) = DATE_TRUNC('month', $2::timestamp)
            """, user_id, month_date)

            return {
                "credits_used": int(row['credits_used']),
                "request_count": int(row['request_count']),
                "user_id": user_id,
                "month": month
            }

        return await self._execute_query(
            query,
            f"Failed to get user monthly usage for user {user_id}, month {month}"
        )

    async def record_usage(self, data: Dict[str, Any]) -> None:
        """
        Record credit usage for an Apollo API operation.

        Args:
            data: Usage record containing:
                - operation_type (str): Type of operation (e.g., 'enrich_organization')
                - credits_used (int): Number of credits consumed
                - user_id (str): User who performed the operation
                - resource_type (str, optional): Type of resource (e.g., 'company', 'contact')
                - resource_id (str, optional): ID of the resource
                - request_metadata (dict, optional): Additional context
        """
        async def query(conn):
            await conn.execute("""
                INSERT INTO apollo_usage (
                    operation_type,
                    credits_used,
                    user_id,
                    resource_type,
                    resource_id,
                    request_metadata
                ) VALUES (
                    $1, $2, $3::uuid, $4, $5::uuid, $6::jsonb
                )
            """,
                data['operation_type'],
                data['credits_used'],
                data['user_id'],
                data.get('resource_type'),
                data.get('resource_id'),
                dict_to_jsonb(data.get('request_metadata', {}))
            )

        await self._execute_query(
            query,
            f"Failed to record Apollo usage for operation {data.get('operation_type')}"
        )

    async def get_usage_by_user(self, month: str) -> List[Dict[str, Any]]:
        """
        Get credit usage breakdown by user for a given month.

        Args:
            month: Month in format 'YYYY-MM'

        Returns:
            List of dicts with user_id, credits_used, request_count
        """
        async def query(conn):
            # Convert month string to datetime
            month_date = strptime_with_fallback(f"{month}-01", "%Y-%m-%d")

            rows = await conn.fetch("""
                SELECT
                    u.id as user_id,
                    u.username,
                    COALESCE(SUM(au.credits_used), 0) as credits_used,
                    COUNT(au.id) as request_count
                FROM users u
                LEFT JOIN apollo_usage au ON au.user_id = u.id
                  AND DATE_TRUNC('month', au.created_at) = DATE_TRUNC('month', $1::timestamp)
                GROUP BY u.id, u.username
                HAVING COUNT(au.id) > 0
                ORDER BY credits_used DESC
            """, month_date)

            return [
                {
                    "user_id": str(row['user_id']),
                    "username": row['username'],
                    "credits_used": int(row['credits_used']),
                    "request_count": int(row['request_count'])
                }
                for row in rows
            ]

        return await self._execute_query(
            query,
            f"Failed to get usage breakdown by user for {month}"
        )

    async def get_usage_by_operation(self, month: str) -> List[Dict[str, Any]]:
        """
        Get credit usage breakdown by operation type for a given month.

        Args:
            month: Month in format 'YYYY-MM'

        Returns:
            List of dicts with operation_type, credits_used, request_count
        """
        async def query(conn):
            # Convert month string to datetime
            month_date = strptime_with_fallback(f"{month}-01", "%Y-%m-%d")

            rows = await conn.fetch("""
                SELECT
                    operation_type,
                    COUNT(*) as request_count,
                    SUM(credits_used) as credits_used
                FROM apollo_usage
                WHERE DATE_TRUNC('month', created_at) = DATE_TRUNC('month', $1::timestamp)
                GROUP BY operation_type
                ORDER BY credits_used DESC
            """, month_date)

            return [
                {
                    "operation_type": row['operation_type'],
                    "request_count": int(row['request_count']),
                    "credits_used": int(row['credits_used'])
                }
                for row in rows
            ]

        return await self._execute_query(
            query,
            f"Failed to get usage breakdown by operation for {month}"
        )

    async def get_recent_usage(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get recent usage records for monitoring.

        Args:
            limit: Maximum number of records to return

        Returns:
            List of usage records sorted by created_at DESC
        """
        async def query(conn):
            rows = await conn.fetch("""
                SELECT
                    au.id,
                    au.operation_type,
                    au.credits_used,
                    au.user_id,
                    u.username,
                    au.resource_type,
                    au.resource_id,
                    au.request_metadata,
                    au.created_at
                FROM apollo_usage au
                LEFT JOIN users u ON u.id = au.user_id
                ORDER BY au.created_at DESC
                LIMIT $1
            """, limit)

            return [
                {
                    "id": str(row['id']),
                    "operation_type": row['operation_type'],
                    "credits_used": row['credits_used'],
                    "user_id": str(row['user_id']) if row['user_id'] else None,
                    "username": row['username'],
                    "resource_type": row['resource_type'],
                    "resource_id": str(row['resource_id']) if row['resource_id'] else None,
                    "request_metadata": jsonb_to_dict(row['request_metadata']),
                    "created_at": row['created_at']
                }
                for row in rows
            ]

        return await self._execute_query(
            query,
            f"Failed to get recent usage (limit={limit})"
        )


# Singleton instance
apollo_usage_dao = ApolloUsageDAO()
