"""
Unified API Usage DAO - Data access for all external API tracking

Consolidates tracking for Apollo, Gmail, and OpenAI APIs into a single table.
"""
from datetime import datetime
from typing import Any, Dict, List

from melting.core.dao.base_dao import BaseDAO
from melting.core.utils.datetime_utils import strptime_with_fallback
from melting.core.utils.jsonb_utils import dict_to_jsonb


class ApiUsageDAO(BaseDAO):
    """
    Unified data access object for all API usage tracking.
    Supports Apollo (credits), Gmail (calls), and OpenAI (tokens).
    """

    async def record_usage(self, data: Dict[str, Any]) -> None:
        """
        Record usage for any external API service.

        Args:
            data: Usage record containing:
                - user_id (str): User who performed the operation
                - service_type (str): 'apollo', 'gmail', 'openai'
                - operation_type (str): Operation name (e.g., 'enrich_organization')
                - units_used (int): Credits/calls/tokens consumed
                - resource_type (str, optional): Type of resource (e.g., 'company')
                - resource_id (str, optional): ID of the resource
                - request_metadata (dict, optional): Additional context
        """
        async def query(conn):
            await conn.execute("""
                INSERT INTO external_api_usage (
                    user_id,
                    service_type,
                    operation_type,
                    units_used,
                    resource_type,
                    resource_id,
                    request_metadata
                ) VALUES (
                    $1::uuid, $2, $3, $4, $5, $6, $7::jsonb
                )
            """,
                data['user_id'],
                data['service_type'],
                data['operation_type'],
                data['units_used'],
                data.get('resource_type'),
                data.get('resource_id'),
                dict_to_jsonb(data.get('request_metadata'))
            )

        await self._execute_query(
            query,
            f"Failed to record {data.get('service_type')} usage"
        )

    async def get_monthly_usage(
        self,
        service_type: str,
        month: str
    ) -> Dict[str, Any]:
        """
        Get total usage for a service in a given month (all users combined).
        Used for global quota checks (Apollo).

        Args:
            service_type: 'apollo', 'gmail', or 'openai'
            month: Month in format 'YYYY-MM' (e.g., '2025-01')

        Returns:
            {
                "units_used": int,
                "request_count": int,
                "service_type": str,
                "month": str
            }
        """
        async def query(conn):
            month_date = strptime_with_fallback(f"{month}-01", "%Y-%m-%d")

            row = await conn.fetchrow("""
                SELECT
                    COALESCE(SUM(units_used), 0) as units_used,
                    COUNT(*) as request_count
                FROM external_api_usage
                WHERE service_type = $1
                  AND DATE_TRUNC('month', created_at) = DATE_TRUNC('month', $2::timestamp)
            """, service_type, month_date)

            return {
                "units_used": int(row['units_used']),
                "request_count": int(row['request_count']),
                "service_type": service_type,
                "month": month
            }

        return await self._execute_query(
            query,
            f"Failed to get monthly usage for {service_type}"
        )

    async def get_daily_usage(
        self,
        service_type: str,
        date: str
    ) -> Dict[str, Any]:
        """
        Get total usage for a service in a given day (all users combined).
        Used for global quota checks (LLM).

        Args:
            service_type: 'apollo', 'gmail', or 'openai'
            date: Date in format 'YYYY-MM-DD'

        Returns:
            {
                "units_used": int,
                "request_count": int,
                "service_type": str,
                "date": str
            }
        """
        async def query(conn):
            date_obj = strptime_with_fallback(date, "%Y-%m-%d")

            row = await conn.fetchrow("""
                SELECT
                    COALESCE(SUM(units_used), 0) as units_used,
                    COUNT(*) as request_count
                FROM external_api_usage
                WHERE service_type = $1
                  AND DATE_TRUNC('day', created_at) = DATE_TRUNC('day', $2::timestamp)
            """, service_type, date_obj)

            return {
                "units_used": int(row['units_used']),
                "request_count": int(row['request_count']),
                "service_type": service_type,
                "date": date
            }

        return await self._execute_query(
            query,
            f"Failed to get daily usage for {service_type}"
        )

    async def get_user_monthly_usage(
        self,
        user_id: str,
        service_type: str,
        month: str
    ) -> Dict[str, Any]:
        """
        Get usage for a specific user in a given month.
        Used for per-user quota checks (Apollo).

        Args:
            user_id: User ID
            service_type: 'apollo', 'gmail', or 'openai'
            month: Month in format 'YYYY-MM'

        Returns:
            {
                "units_used": int,
                "request_count": int,
                "user_id": str,
                "service_type": str,
                "month": str
            }
        """
        async def query(conn):
            month_date = strptime_with_fallback(f"{month}-01", "%Y-%m-%d")

            row = await conn.fetchrow("""
                SELECT
                    COALESCE(SUM(units_used), 0) as units_used,
                    COUNT(*) as request_count
                FROM external_api_usage
                WHERE user_id = $1::uuid
                  AND service_type = $2
                  AND DATE_TRUNC('month', created_at) = DATE_TRUNC('month', $3::timestamp)
            """, user_id, service_type, month_date)

            return {
                "units_used": int(row['units_used']),
                "request_count": int(row['request_count']),
                "user_id": user_id,
                "service_type": service_type,
                "month": month
            }

        return await self._execute_query(
            query,
            f"Failed to get user monthly usage for {service_type}"
        )

    async def get_user_daily_usage(
        self,
        user_id: str,
        service_type: str,
        date: str
    ) -> Dict[str, Any]:
        """
        Get usage for a specific user in a given day.
        Used for per-user quota checks (LLM).

        Args:
            user_id: User ID
            service_type: 'apollo', 'gmail', or 'openai'
            date: Date in format 'YYYY-MM-DD'

        Returns:
            {
                "units_used": int,
                "request_count": int,
                "user_id": str,
                "service_type": str,
                "date": str
            }
        """
        async def query(conn):
            date_obj = strptime_with_fallback(date, "%Y-%m-%d")

            row = await conn.fetchrow("""
                SELECT
                    COALESCE(SUM(units_used), 0) as units_used,
                    COUNT(*) as request_count
                FROM external_api_usage
                WHERE user_id = $1::uuid
                  AND service_type = $2
                  AND DATE_TRUNC('day', created_at) = DATE_TRUNC('day', $3::timestamp)
            """, user_id, service_type, date_obj)

            return {
                "units_used": int(row['units_used']),
                "request_count": int(row['request_count']),
                "user_id": user_id,
                "service_type": service_type,
                "date": date
            }

        return await self._execute_query(
            query,
            f"Failed to get user daily usage for {service_type}"
        )

    async def get_user_usage_breakdown(
        self,
        user_id: str,
        service_type: str,
        period_start: datetime,
        period_end: datetime
    ) -> Dict[str, Any]:
        """
        Get detailed usage breakdown by operation type for a user.
        Used for user activity summary.

        Args:
            user_id: User ID
            service_type: 'apollo', 'gmail', or 'openai'
            period_start: Start of period
            period_end: End of period

        Returns:
            {
                "total_units": int,
                "request_count": int,
                "operations": {
                    "operation_name": units_used,
                    ...
                }
            }
        """
        async def query(conn):
            rows = await conn.fetch("""
                SELECT
                    operation_type,
                    SUM(units_used) as units_used,
                    COUNT(*) as request_count
                FROM external_api_usage
                WHERE user_id = $1::uuid
                  AND service_type = $2
                  AND created_at >= $3
                  AND created_at < $4
                GROUP BY operation_type
                ORDER BY units_used DESC
            """, user_id, service_type, period_start, period_end)

            operations = {}
            total_units = 0
            total_requests = 0

            for row in rows:
                operations[row['operation_type']] = int(row['units_used'])
                total_units += int(row['units_used'])
                total_requests += int(row['request_count'])

            return {
                "total_units": total_units,
                "request_count": total_requests,
                "operations": operations
            }

        return await self._execute_query(
            query,
            f"Failed to get user usage breakdown for {service_type}"
        )

    async def get_usage_breakdown_by_user(
        self,
        service_type: str,
        period_start: datetime,
        period_end: datetime
    ) -> List[Dict[str, Any]]:
        """
        Get usage breakdown by user for admin dashboard.

        Args:
            service_type: 'apollo', 'gmail', or 'openai'
            period_start: Start of period
            period_end: End of period

        Returns:
            List of {user_id, username, units_used, request_count}
        """
        async def query(conn):
            rows = await conn.fetch("""
                SELECT
                    u.id as user_id,
                    u.email as username,
                    COALESCE(SUM(au.units_used), 0) as units_used,
                    COUNT(au.id) as request_count
                FROM users u
                LEFT JOIN external_api_usage au ON au.user_id = u.id
                  AND au.service_type = $1
                  AND au.created_at >= $2
                  AND au.created_at < $3
                GROUP BY u.id, u.email
                HAVING COUNT(au.id) > 0
                ORDER BY units_used DESC
            """, service_type, period_start, period_end)

            return [
                {
                    "user_id": str(row['user_id']),
                    "username": row['username'],
                    "units_used": int(row['units_used']),
                    "request_count": int(row['request_count'])
                }
                for row in rows
            ]

        return await self._execute_query(
            query,
            f"Failed to get usage breakdown by user for {service_type}"
        )

    async def get_usage_breakdown_by_operation(
        self,
        service_type: str,
        period_start: datetime,
        period_end: datetime
    ) -> List[Dict[str, Any]]:
        """
        Get usage breakdown by operation type for admin dashboard.

        Args:
            service_type: 'apollo', 'gmail', or 'openai'
            period_start: Start of period
            period_end: End of period

        Returns:
            List of {operation_type, units_used, request_count}
        """
        async def query(conn):
            rows = await conn.fetch("""
                SELECT
                    operation_type,
                    SUM(units_used) as units_used,
                    COUNT(*) as request_count
                FROM external_api_usage
                WHERE service_type = $1
                  AND created_at >= $2
                  AND created_at < $3
                GROUP BY operation_type
                ORDER BY units_used DESC
            """, service_type, period_start, period_end)

            return [
                {
                    "operation_type": row['operation_type'],
                    "units_used": int(row['units_used']),
                    "request_count": int(row['request_count'])
                }
                for row in rows
            ]

        return await self._execute_query(
            query,
            f"Failed to get usage breakdown by operation for {service_type}"
        )

    async def get_all_services_usage_for_user(
        self,
        user_id: str,
        period_start: datetime,
        period_end: datetime
    ) -> Dict[str, Dict[str, Any]]:
        """
        Get usage summary across all services for a user.
        Used for user activity page.

        Args:
            user_id: User ID
            period_start: Start of period
            period_end: End of period

        Returns:
            {
                "apollo": {"units_used": int, "operations": {...}},
                "gmail": {"units_used": int, "operations": {...}},
                "openai": {"units_used": int, "operations": {...}}
            }
        """
        async def query(conn):
            rows = await conn.fetch("""
                SELECT
                    service_type,
                    operation_type,
                    SUM(units_used) as units_used,
                    COUNT(*) as request_count
                FROM external_api_usage
                WHERE user_id = $1::uuid
                  AND created_at >= $2
                  AND created_at < $3
                GROUP BY service_type, operation_type
                ORDER BY service_type, units_used DESC
            """, user_id, period_start, period_end)

            # Initialize all services
            result = {
                "apollo": {"units_used": 0, "request_count": 0, "operations": {}},
                "gmail": {"units_used": 0, "request_count": 0, "operations": {}},
                "openai": {"units_used": 0, "request_count": 0, "operations": {}},
                "career_scrape": {"units_used": 0, "request_count": 0, "operations": {}},
            }

            for row in rows:
                service = row['service_type']
                if service in result:
                    units = int(row['units_used'])
                    result[service]['units_used'] += units
                    result[service]['request_count'] += int(row['request_count'])
                    result[service]['operations'][row['operation_type']] = units

            return result

        return await self._execute_query(
            query,
            "Failed to get usage summary for user"
        )

    async def get_detailed_usage_for_user(
        self,
        user_id: str,
        period_start: datetime,
        period_end: datetime
    ) -> Dict[str, Dict[str, Any]]:
        """
        Get detailed usage breakdown for a user with per-operation request counts.
        Used for detailed user usage page.

        Args:
            user_id: User ID
            period_start: Start of period
            period_end: End of period

        Returns:
            {
                "apollo": {
                    "units_used": int,
                    "request_count": int,
                    "operations": {
                        "operation_name": {"units": int, "requests": int},
                        ...
                    }
                },
                ...
            }
        """
        async def query(conn):
            rows = await conn.fetch("""
                SELECT
                    service_type,
                    operation_type,
                    SUM(units_used) as units_used,
                    COUNT(*) as request_count
                FROM external_api_usage
                WHERE user_id = $1::uuid
                  AND created_at >= $2
                  AND created_at < $3
                GROUP BY service_type, operation_type
                ORDER BY service_type, units_used DESC
            """, user_id, period_start, period_end)

            # Initialize all services
            result = {
                "apollo": {"units_used": 0, "request_count": 0, "operations": {}},
                "gmail": {"units_used": 0, "request_count": 0, "operations": {}},
                "openai": {"units_used": 0, "request_count": 0, "operations": {}}
            }

            for row in rows:
                service = row['service_type']
                if service in result:
                    units = int(row['units_used'])
                    requests = int(row['request_count'])
                    result[service]['units_used'] += units
                    result[service]['request_count'] += requests
                    result[service]['operations'][row['operation_type']] = {
                        "units": units,
                        "requests": requests
                    }

            return result

        return await self._execute_query(
            query,
            "Failed to get detailed usage for user"
        )

    async def get_platform_usage_summary(
        self,
        period_start: datetime,
        period_end: datetime
    ) -> Dict[str, Dict[str, Any]]:
        """
        Get platform-wide usage summary across all services.
        Used for admin dashboard.

        Args:
            period_start: Start of period
            period_end: End of period

        Returns:
            {
                "apollo": {"units_used": int, "request_count": int, "user_count": int},
                "gmail": {"units_used": int, "request_count": int, "user_count": int},
                "openai": {"units_used": int, "request_count": int, "user_count": int}
            }
        """
        async def query(conn):
            rows = await conn.fetch("""
                SELECT
                    service_type,
                    SUM(units_used) as units_used,
                    COUNT(*) as request_count,
                    COUNT(DISTINCT user_id) as user_count
                FROM external_api_usage
                WHERE created_at >= $1
                  AND created_at < $2
                GROUP BY service_type
            """, period_start, period_end)

            # Initialize all services
            result = {
                "apollo": {"units_used": 0, "request_count": 0, "user_count": 0},
                "gmail": {"units_used": 0, "request_count": 0, "user_count": 0},
                "openai": {"units_used": 0, "request_count": 0, "user_count": 0},
                "career_scrape": {"units_used": 0, "request_count": 0, "user_count": 0},
            }

            for row in rows:
                service = row['service_type']
                if service in result:
                    result[service] = {
                        "units_used": int(row['units_used']),
                        "request_count": int(row['request_count']),
                        "user_count": int(row['user_count'])
                    }

            return result

        return await self._execute_query(
            query,
            "Failed to get platform usage summary"
        )


    async def get_monthly_cost(
        self,
        service_type: str,
        month: str
    ) -> Dict[str, Any]:
        """
        Get total cost from request_metadata JSONB for a service in a given month.

        Args:
            service_type: 'openai', 'apollo', etc.
            month: Month in format 'YYYY-MM'

        Returns:
            {"total_cost_cents": float, "request_count": int}
        """
        async def query(conn):
            month_date = strptime_with_fallback(f"{month}-01", "%Y-%m-%d")

            row = await conn.fetchrow("""
                SELECT
                    COALESCE(SUM((request_metadata->>'cost_cents')::numeric), 0) as total_cost_cents,
                    COUNT(*) as request_count
                FROM external_api_usage
                WHERE service_type = $1
                  AND DATE_TRUNC('month', created_at) = DATE_TRUNC('month', $2::timestamp)
            """, service_type, month_date)

            return {
                "total_cost_cents": float(row['total_cost_cents']),
                "request_count": int(row['request_count']),
            }

        return await self._execute_query(
            query,
            f"Failed to get monthly cost for {service_type}"
        )

    async def get_cost_breakdown_by_operation(
        self,
        service_type: str,
        period_start: datetime,
        period_end: datetime
    ) -> List[Dict[str, Any]]:
        """
        Get cost and token usage grouped by operation_type.

        Returns:
            List of {operation_type, units_used, cost_cents, request_count}
        """
        async def query(conn):
            rows = await conn.fetch("""
                SELECT
                    operation_type,
                    SUM(units_used) as units_used,
                    COALESCE(SUM((request_metadata->>'cost_cents')::numeric), 0) as cost_cents,
                    COUNT(*) as request_count
                FROM external_api_usage
                WHERE service_type = $1
                  AND created_at >= $2
                  AND created_at < $3
                GROUP BY operation_type
                ORDER BY cost_cents DESC
            """, service_type, period_start, period_end)

            return [
                {
                    "operation_type": row['operation_type'],
                    "units_used": int(row['units_used']),
                    "cost_cents": float(row['cost_cents']),
                    "request_count": int(row['request_count']),
                }
                for row in rows
            ]

        return await self._execute_query(
            query,
            f"Failed to get cost breakdown by operation for {service_type}"
        )

    async def get_cost_breakdown_by_user(
        self,
        service_type: str,
        period_start: datetime,
        period_end: datetime
    ) -> List[Dict[str, Any]]:
        """
        Get cost and token usage grouped by user.

        Returns:
            List of {user_id, username, units_used, cost_cents, request_count}
        """
        async def query(conn):
            rows = await conn.fetch("""
                SELECT
                    u.id as user_id,
                    u.email as username,
                    COALESCE(SUM(au.units_used), 0) as units_used,
                    COALESCE(SUM((au.request_metadata->>'cost_cents')::numeric), 0) as cost_cents,
                    COUNT(au.id) as request_count
                FROM users u
                LEFT JOIN external_api_usage au ON au.user_id = u.id
                  AND au.service_type = $1
                  AND au.created_at >= $2
                  AND au.created_at < $3
                GROUP BY u.id, u.email
                HAVING COUNT(au.id) > 0
                ORDER BY cost_cents DESC
            """, service_type, period_start, period_end)

            return [
                {
                    "user_id": str(row['user_id']),
                    "username": row['username'],
                    "units_used": int(row['units_used']),
                    "cost_cents": float(row['cost_cents']),
                    "request_count": int(row['request_count']),
                }
                for row in rows
            ]

        return await self._execute_query(
            query,
            f"Failed to get cost breakdown by user for {service_type}"
        )


    async def get_user_rolling_usage(
        self,
        user_id: str,
        service_type: str,
        days: int = 30,
    ) -> Dict[str, Any]:
        """Get usage for a user over the last N days (rolling window)."""
        async def query(conn):
            row = await conn.fetchrow("""
                SELECT
                    COALESCE(SUM(units_used), 0) as units_used,
                    COUNT(*) as request_count
                FROM external_api_usage
                WHERE user_id = $1::uuid
                  AND service_type = $2
                  AND created_at >= NOW() - ($3 * INTERVAL '1 day')
            """, user_id, service_type, days)

            return {
                "units_used": int(row['units_used']),
                "request_count": int(row['request_count']),
                "user_id": user_id,
                "service_type": service_type,
                "days": days,
            }

        return await self._execute_query(
            query,
            f"Failed to get rolling usage for {service_type}"
        )

    async def get_rolling_usage(
        self,
        service_type: str,
        days: int = 30,
    ) -> Dict[str, Any]:
        """Get total usage across all users over the last N days (rolling window)."""
        async def query(conn):
            row = await conn.fetchrow("""
                SELECT
                    COALESCE(SUM(units_used), 0) as units_used,
                    COUNT(*) as request_count
                FROM external_api_usage
                WHERE service_type = $1
                  AND created_at >= NOW() - ($2 * INTERVAL '1 day')
            """, service_type, days)

            return {
                "units_used": int(row['units_used']),
                "request_count": int(row['request_count']),
                "service_type": service_type,
                "days": days,
            }

        return await self._execute_query(
            query,
            f"Failed to get rolling usage for {service_type}"
        )


api_usage_dao = ApiUsageDAO()
