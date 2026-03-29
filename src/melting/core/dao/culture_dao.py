"""
Culture DAO - manages culture review data on company records.

Tables accessed:
- companies (culture_review columns)
"""

import json
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.models.entities import Company
from melting.core.utils.jsonb_utils import row_to_dict


class CultureDAO(BaseDAO):
    """Data access for culture review and scraped content operations."""

    async def save_scraped_content(
        self,
        company_id: str,
        scraped_content: Dict[str, Any],
    ) -> Company:
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE companies
                SET culture_scraped_content = $2::jsonb,
                    culture_review_status = 'scraped'
                WHERE id = $1
                RETURNING *
                """,
                company_id,
                json.dumps(scraped_content),
            )
            return Company(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to save scraped culture content")

    async def get_scraped_content(self, company_id: str) -> Optional[Dict[str, Any]]:
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT culture_scraped_content, culture_review_status
                FROM companies
                WHERE id = $1
                """,
                company_id,
            )
            if row and row["culture_scraped_content"]:
                return {
                    "content": row_to_dict(row)["culture_scraped_content"],
                    "status": row["culture_review_status"],
                }
            return None

        return await self._execute_query(query, "Failed to fetch scraped culture content")

    async def save_review(
        self,
        company_id: str,
        review: Dict[str, Any],
    ) -> Company:
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE companies
                SET culture_review = $2::jsonb,
                    culture_review_generated_at = NOW(),
                    culture_review_status = 'complete'
                WHERE id = $1
                RETURNING *
                """,
                company_id,
                json.dumps(review),
            )
            return Company(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to save culture review")

    async def get_review(self, company_id: str) -> Optional[Dict[str, Any]]:
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT culture_review, culture_review_generated_at, culture_review_status
                FROM companies
                WHERE id = $1
                """,
                company_id,
            )
            if row and row["culture_review"]:
                return {
                    "review": row_to_dict(row)["culture_review"],
                    "generated_at": row["culture_review_generated_at"],
                    "status": row["culture_review_status"],
                }
            return None

        return await self._execute_query(query, "Failed to fetch culture review")

    async def get_companies_needing_refresh(
        self,
        max_age_days: int = 90,
        limit: int = 50,
    ) -> List[Company]:
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM companies
                WHERE website IS NOT NULL
                AND (
                    culture_review_status IS NULL
                    OR (
                        culture_review_status = 'complete'
                        AND culture_review_generated_at < NOW() - INTERVAL '1 day' * $1
                    )
                    OR culture_review_status = 'failed'
                )
                AND (culture_review_status IS NULL OR culture_review_status NOT IN ('queued', 'processing', 'scraped'))
                ORDER BY culture_review_generated_at ASC NULLS FIRST
                LIMIT $2
                """,
                max_age_days,
                limit,
            )
            return [Company(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch companies for culture refresh")


culture_dao = CultureDAO()
