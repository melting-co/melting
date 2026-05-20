"""
MCP OAuth Data Access Object

Handles OAuth 2.1 data operations for MCP server authentication:
- OAuth clients (registered + CIMD)
- Authorization codes (PKCE)
- User consents
- Access/refresh tokens
"""

import hashlib
import json
import secrets
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO


class McpOAuthDAO(BaseDAO):
    """Data access object for MCP OAuth tables."""

    # =========================================================================
    # CLIENTS
    # =========================================================================

    async def create_client(
        self,
        client_id: str,
        client_name: str,
        redirect_uris: List[str],
        grant_types: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Register a new OAuth client.

        Args:
            client_id: Client identifier (URL for CIMD, generated for registered)
            client_name: Human-readable client name
            redirect_uris: List of allowed redirect URIs
            grant_types: Allowed grant types (defaults to auth_code + refresh)

        Returns:
            Client dict with all fields
        """
        if grant_types is None:
            grant_types = ["authorization_code", "refresh_token"]

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO mcp_oauth_clients (client_id, client_name, redirect_uris, grant_types)
                VALUES ($1, $2, $3, $4)
                RETURNING *
                """,
                client_id,
                client_name,
                json.dumps(redirect_uris),
                json.dumps(grant_types),
            )
            return self._row_to_client(row)

        return await self._execute_query(query, "Failed to create OAuth client")

    async def get_client(self, client_id: str) -> Optional[Dict[str, Any]]:
        """Get OAuth client by client_id."""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM mcp_oauth_clients WHERE client_id = $1",
                client_id,
            )
            return self._row_to_client(row) if row else None

        return await self._execute_query(query, "Failed to fetch OAuth client")

    async def get_dynamic_client_by_name(self, client_name: str) -> Optional[Dict[str, Any]]:
        """Get an existing dynamically-registered client by name."""
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM mcp_oauth_clients
                WHERE client_name = $1 AND client_id LIKE 'mcp_cid_%'
                ORDER BY created_at ASC
                LIMIT 1
                """,
                client_name,
            )
            return self._row_to_client(row) if row else None

        return await self._execute_query(query, "Failed to fetch client by name")

    async def client_exists(self, client_id: str) -> bool:
        """Check if a client exists."""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT 1 FROM mcp_oauth_clients WHERE client_id = $1",
                client_id,
            )
            return row is not None

        return await self._execute_query(query, "Failed to check client existence")

    # =========================================================================
    # AUTHORIZATION CODES
    # =========================================================================

    async def create_authorization_code(
        self,
        client_id: str,
        user_id: str,
        redirect_uri: str,
        code_challenge: str,
        code_challenge_method: str,
        scope: Optional[str] = None,
        resource: Optional[str] = None,
        expires_in_seconds: int = 600,  # 10 minutes per OAuth 2.1 spec
    ) -> str:
        """
        Create a new authorization code.

        Returns the plaintext code (only returned once, stored as hash).
        """
        code = secrets.token_urlsafe(32)
        code_hash = hashlib.sha256(code.encode()).hexdigest()
        expires_at = datetime.utcnow() + timedelta(seconds=expires_in_seconds)

        async def query(conn):
            await conn.execute(
                """
                INSERT INTO mcp_oauth_authorization_codes
                (code_hash, client_id, user_id, redirect_uri, code_challenge,
                 code_challenge_method, scope, resource, expires_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                """,
                code_hash,
                client_id,
                user_id,
                redirect_uri,
                code_challenge,
                code_challenge_method,
                scope,
                resource,
                expires_at,
            )
            return code

        return await self._execute_query(query, "Failed to create authorization code")

    async def get_authorization_code(self, code: str) -> Optional[Dict[str, Any]]:
        """
        Get authorization code by plaintext code.

        Returns None if code doesn't exist, is expired, or already used.
        """
        code_hash = hashlib.sha256(code.encode()).hexdigest()

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM mcp_oauth_authorization_codes
                WHERE code_hash = $1
                  AND expires_at > NOW()
                  AND used_at IS NULL
                """,
                code_hash,
            )
            if not row:
                return None
            return {
                "code_hash": row["code_hash"],
                "client_id": row["client_id"],
                "user_id": str(row["user_id"]),
                "redirect_uri": row["redirect_uri"],
                "code_challenge": row["code_challenge"],
                "code_challenge_method": row["code_challenge_method"],
                "scope": row["scope"],
                "resource": row["resource"],
                "expires_at": row["expires_at"],
            }

        return await self._execute_query(query, "Failed to fetch authorization code")

    async def mark_code_used(self, code: str) -> bool:
        """
        Mark an authorization code as used (single-use enforcement).

        Returns True if marked, False if already used or not found.
        """
        code_hash = hashlib.sha256(code.encode()).hexdigest()

        async def query(conn):
            result = await conn.execute(
                """
                UPDATE mcp_oauth_authorization_codes
                SET used_at = NOW()
                WHERE code_hash = $1 AND used_at IS NULL
                """,
                code_hash,
            )
            return result == "UPDATE 1"

        return await self._execute_query(query, "Failed to mark code as used")

    # =========================================================================
    # CONSENTS
    # =========================================================================

    async def create_consent(
        self,
        user_id: str,
        client_id: str,
        scopes: List[str],
    ) -> Dict[str, Any]:
        """
        Record user consent for a client+scopes combination.

        Scopes are stored as sorted JSONB array for consistent uniqueness.
        """
        sorted_scopes = sorted(scopes)

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO mcp_oauth_consents (user_id, client_id, scopes)
                VALUES ($1, $2, $3)
                ON CONFLICT (user_id, client_id, scopes) DO UPDATE
                SET revoked_at = NULL, granted_at = NOW()
                RETURNING *
                """,
                user_id,
                client_id,
                json.dumps(sorted_scopes),
            )
            return self._row_to_consent(row)

        return await self._execute_query(query, "Failed to create consent")

    async def get_consent(
        self,
        user_id: str,
        client_id: str,
        scopes: List[str],
    ) -> Optional[Dict[str, Any]]:
        """
        Get existing consent for user+client+scopes.

        Returns None if no consent or consent is revoked.
        """
        sorted_scopes = sorted(scopes)

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM mcp_oauth_consents
                WHERE user_id = $1
                  AND client_id = $2
                  AND scopes = $3
                  AND revoked_at IS NULL
                """,
                user_id,
                client_id,
                json.dumps(sorted_scopes),
            )
            return self._row_to_consent(row) if row else None

        return await self._execute_query(query, "Failed to fetch consent")

    async def get_user_consents(self, user_id: str) -> List[Dict[str, Any]]:
        """Get all active consents for a user (for settings page)."""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT c.*, oc.client_name
                FROM mcp_oauth_consents c
                JOIN mcp_oauth_clients oc ON c.client_id = oc.client_id
                WHERE c.user_id = $1 AND c.revoked_at IS NULL
                ORDER BY c.granted_at DESC
                """,
                user_id,
            )
            return [
                {
                    **self._row_to_consent(row),
                    "client_name": row["client_name"],
                }
                for row in rows
            ]

        return await self._execute_query(query, "Failed to fetch user consents")

    async def revoke_consent(self, user_id: str, client_id: str) -> bool:
        """
        Revoke all consents for a user+client combination.

        Returns True if any consents were revoked.
        """
        async def query(conn):
            result = await conn.execute(
                """
                UPDATE mcp_oauth_consents
                SET revoked_at = NOW()
                WHERE user_id = $1 AND client_id = $2 AND revoked_at IS NULL
                """,
                user_id,
                client_id,
            )
            return "UPDATE 0" not in result

        return await self._execute_query(query, "Failed to revoke consent")

    # =========================================================================
    # TOKENS
    # =========================================================================

    async def create_token(
        self,
        client_id: str,
        user_id: str,
        access_token_jti: str,
        refresh_token: str,
        scope: Optional[str],
        resource: Optional[str],
        access_token_expires_at: datetime,
        refresh_token_expires_at: datetime,
    ) -> Dict[str, Any]:
        """
        Create a new token record.

        Args:
            access_token_jti: JWT ID for the access token
            refresh_token: Plaintext refresh token (stored as hash)

        Returns:
            Token record dict
        """
        refresh_token_hash = hashlib.sha256(refresh_token.encode()).hexdigest()

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO mcp_oauth_tokens
                (client_id, user_id, access_token_jti, refresh_token_hash,
                 scope, resource, access_token_expires_at, refresh_token_expires_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                RETURNING *
                """,
                client_id,
                user_id,
                access_token_jti,
                refresh_token_hash,
                scope,
                resource,
                access_token_expires_at,
                refresh_token_expires_at,
            )
            return self._row_to_token(row)

        return await self._execute_query(query, "Failed to create token")

    async def get_token_by_jti(self, jti: str) -> Optional[Dict[str, Any]]:
        """Get token by access token JTI (for revocation check)."""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM mcp_oauth_tokens WHERE access_token_jti = $1",
                jti,
            )
            return self._row_to_token(row) if row else None

        return await self._execute_query(query, "Failed to fetch token by JTI")

    async def get_token_by_refresh_hash(
        self, refresh_token: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get token by refresh token (checks both current and grace period previous).

        Returns None if token doesn't exist, is expired, or is revoked.
        """
        refresh_hash = hashlib.sha256(refresh_token.encode()).hexdigest()

        async def query(conn):
            # Check current refresh token
            row = await conn.fetchrow(
                """
                SELECT * FROM mcp_oauth_tokens
                WHERE refresh_token_hash = $1
                  AND refresh_token_expires_at > NOW()
                  AND revoked_at IS NULL
                """,
                refresh_hash,
            )
            if row:
                return self._row_to_token(row)

            # Check previous refresh token (grace period)
            row = await conn.fetchrow(
                """
                SELECT * FROM mcp_oauth_tokens
                WHERE previous_refresh_token_hash = $1
                  AND previous_token_expires_at > NOW()
                  AND revoked_at IS NULL
                """,
                refresh_hash,
            )
            return self._row_to_token(row) if row else None

        return await self._execute_query(query, "Failed to fetch token by refresh")

    async def rotate_refresh_token(
        self,
        token_id: str,
        new_access_token_jti: str,
        new_refresh_token: str,
        new_access_token_expires_at: datetime,
        new_refresh_token_expires_at: datetime,
        grace_period_seconds: int = 30,
    ) -> Dict[str, Any]:
        """
        Rotate refresh token with grace period for the old token.

        The previous refresh token remains valid for grace_period_seconds.
        """
        new_refresh_hash = hashlib.sha256(new_refresh_token.encode()).hexdigest()
        grace_expires = datetime.utcnow() + timedelta(seconds=grace_period_seconds)

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE mcp_oauth_tokens
                SET previous_refresh_token_hash = refresh_token_hash,
                    previous_token_expires_at = $1,
                    refresh_token_hash = $2,
                    access_token_jti = $3,
                    access_token_expires_at = $4,
                    refresh_token_expires_at = $5
                WHERE id = $6
                RETURNING *
                """,
                grace_expires,
                new_refresh_hash,
                new_access_token_jti,
                new_access_token_expires_at,
                new_refresh_token_expires_at,
                token_id,
            )
            return self._row_to_token(row)

        return await self._execute_query(query, "Failed to rotate refresh token")

    async def lookup_and_rotate_refresh_token(
        self,
        refresh_token: str,
        new_access_token_jti: str,
        new_refresh_token: str,
        new_access_token_expires_at: datetime,
        new_refresh_token_expires_at: datetime,
        grace_period_seconds: int,
        expected_client_id: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Atomically validate a refresh token and rotate it.

        Runs the lookup + rotation in a single transaction with SELECT ... FOR
        UPDATE so concurrent refreshes serialize on the row instead of racing.

        The previous_refresh_token_hash slot is set to the *just-used* hash, not
        whatever happens to be in the column at update time. That keeps the
        token the client just sent valid for the grace window even if a second
        request rotates again before this one's response is processed.

        Returns the rotated row, or None if the refresh token didn't match a
        live token row (no match / revoked / expired / wrong client).
        """
        used_hash = hashlib.sha256(refresh_token.encode()).hexdigest()
        new_refresh_hash = hashlib.sha256(new_refresh_token.encode()).hexdigest()
        grace_expires = datetime.utcnow() + timedelta(seconds=grace_period_seconds)

        async def txn(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM mcp_oauth_tokens
                WHERE revoked_at IS NULL
                  AND client_id = $2
                  AND (
                        (refresh_token_hash = $1
                         AND refresh_token_expires_at > NOW())
                     OR (previous_refresh_token_hash = $1
                         AND previous_token_expires_at > NOW())
                      )
                FOR UPDATE
                """,
                used_hash,
                expected_client_id,
            )
            if not row:
                return None

            updated = await conn.fetchrow(
                """
                UPDATE mcp_oauth_tokens
                SET previous_refresh_token_hash = $1,
                    previous_token_expires_at = $2,
                    refresh_token_hash = $3,
                    access_token_jti = $4,
                    access_token_expires_at = $5,
                    refresh_token_expires_at = $6
                WHERE id = $7
                RETURNING *
                """,
                used_hash,
                grace_expires,
                new_refresh_hash,
                new_access_token_jti,
                new_access_token_expires_at,
                new_refresh_token_expires_at,
                row["id"],
            )
            return self._row_to_token(updated)

        return await self._execute_in_transaction(
            txn, "Failed to rotate refresh token"
        )

    async def diagnose_refresh_token(self, refresh_token: str) -> Dict[str, Any]:
        """
        Classify why a refresh token lookup failed.

        Used for diagnostic logging on the 400 path so we can tell the
        common failure modes apart without storing the plaintext token.
        """
        used_hash = hashlib.sha256(refresh_token.encode()).hexdigest()

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT
                    refresh_token_hash = $1                AS matched_current,
                    previous_refresh_token_hash = $1       AS matched_previous,
                    revoked_at IS NOT NULL                 AS is_revoked,
                    refresh_token_expires_at <= NOW()      AS refresh_expired,
                    previous_token_expires_at <= NOW()
                        OR previous_token_expires_at IS NULL AS grace_expired,
                    client_id,
                    user_id
                FROM mcp_oauth_tokens
                WHERE refresh_token_hash = $1
                   OR previous_refresh_token_hash = $1
                ORDER BY created_at DESC
                LIMIT 1
                """,
                used_hash,
            )
            if not row:
                return {
                    "matched": "no_row",
                    "reason": "unknown_refresh_token",
                    "client_id": None,
                    "user_id": None,
                }

            if row["is_revoked"]:
                reason = "revoked"
            elif row["matched_current"] and row["refresh_expired"]:
                reason = "refresh_expired"
            elif row["matched_previous"] and row["grace_expired"]:
                reason = "grace_expired"
            else:
                reason = "other"

            matched = "current" if row["matched_current"] else "previous"
            return {
                "matched": matched,
                "reason": reason,
                "client_id": row["client_id"],
                "user_id": str(row["user_id"]),
            }

        return await self._execute_query(query, "Failed to diagnose refresh token")

    async def revoke_token(self, token_id: str) -> bool:
        """Revoke a specific token by ID."""
        async def query(conn):
            result = await conn.execute(
                """
                UPDATE mcp_oauth_tokens
                SET revoked_at = NOW()
                WHERE id = $1 AND revoked_at IS NULL
                """,
                token_id,
            )
            return result == "UPDATE 1"

        return await self._execute_query(query, "Failed to revoke token")

    async def revoke_token_by_jti(self, jti: str) -> bool:
        """Revoke a token by its access token JTI."""
        async def query(conn):
            result = await conn.execute(
                """
                UPDATE mcp_oauth_tokens
                SET revoked_at = NOW()
                WHERE access_token_jti = $1 AND revoked_at IS NULL
                """,
                jti,
            )
            return result == "UPDATE 1"

        return await self._execute_query(query, "Failed to revoke token by JTI")

    async def revoke_tokens_for_client(self, user_id: str, client_id: str) -> int:
        """
        Revoke all tokens for a user+client combination.

        Returns count of revoked tokens.
        """
        async def query(conn):
            result = await conn.execute(
                """
                UPDATE mcp_oauth_tokens
                SET revoked_at = NOW()
                WHERE user_id = $1 AND client_id = $2 AND revoked_at IS NULL
                """,
                user_id,
                client_id,
            )
            # Parse "UPDATE N" to get count
            count = int(result.split()[1]) if result.startswith("UPDATE") else 0
            return count

        return await self._execute_query(query, "Failed to revoke tokens for client")

    async def is_token_revoked(self, jti: str) -> bool:
        """Check if a token is revoked (for revocation cache miss)."""
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT revoked_at FROM mcp_oauth_tokens
                WHERE access_token_jti = $1
                """,
                jti,
            )
            # If no record exists, treat as not revoked (JWT will fail signature check)
            # If record exists with revoked_at, it's revoked
            return row is not None and row["revoked_at"] is not None

        return await self._execute_query(query, "Failed to check token revocation")

    # =========================================================================
    # CLEANUP (for scheduled tasks)
    # =========================================================================

    async def cleanup_expired_codes(self) -> int:
        """Delete expired or used authorization codes."""
        async def query(conn):
            result = await conn.execute(
                """
                DELETE FROM mcp_oauth_authorization_codes
                WHERE used_at IS NOT NULL OR expires_at < NOW()
                """
            )
            count = int(result.split()[1]) if result.startswith("DELETE") else 0
            return count

        return await self._execute_query(query, "Failed to cleanup expired codes")

    async def cleanup_expired_tokens(self, days_after_expiry: int = 7) -> int:
        """Delete tokens that expired more than N days ago."""
        async def query(conn):
            result = await conn.execute(
                """
                DELETE FROM mcp_oauth_tokens
                WHERE refresh_token_expires_at < NOW() - INTERVAL '%s days'
                   OR (revoked_at IS NOT NULL AND revoked_at < NOW() - INTERVAL '%s days')
                """,
                days_after_expiry,
                days_after_expiry,
            )
            count = int(result.split()[1]) if result.startswith("DELETE") else 0
            return count

        return await self._execute_query(query, "Failed to cleanup expired tokens")

    async def cleanup_grace_period_tokens(self) -> int:
        """Clear expired grace period refresh tokens."""
        async def query(conn):
            result = await conn.execute(
                """
                UPDATE mcp_oauth_tokens
                SET previous_refresh_token_hash = NULL,
                    previous_token_expires_at = NULL
                WHERE previous_token_expires_at < NOW()
                """
            )
            count = int(result.split()[1]) if result.startswith("UPDATE") else 0
            return count

        return await self._execute_query(query, "Failed to cleanup grace period tokens")

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _row_to_client(self, row) -> Dict[str, Any]:
        """Convert database row to client dict."""
        redirect_uris = row["redirect_uris"]
        if isinstance(redirect_uris, str):
            redirect_uris = json.loads(redirect_uris)

        grant_types = row["grant_types"]
        if isinstance(grant_types, str):
            grant_types = json.loads(grant_types)

        return {
            "client_id": row["client_id"],
            "client_name": row["client_name"],
            "redirect_uris": redirect_uris,
            "grant_types": grant_types,
            "created_at": row["created_at"],
        }

    def _row_to_consent(self, row) -> Dict[str, Any]:
        """Convert database row to consent dict."""
        scopes = row["scopes"]
        if isinstance(scopes, str):
            scopes = json.loads(scopes)

        return {
            "id": str(row["id"]),
            "user_id": str(row["user_id"]),
            "client_id": row["client_id"],
            "scopes": scopes,
            "granted_at": row["granted_at"],
            "revoked_at": row["revoked_at"],
        }

    def _row_to_token(self, row) -> Dict[str, Any]:
        """Convert database row to token dict."""
        return {
            "id": str(row["id"]),
            "client_id": row["client_id"],
            "user_id": str(row["user_id"]),
            "access_token_jti": row["access_token_jti"],
            "refresh_token_hash": row["refresh_token_hash"],
            "previous_refresh_token_hash": row["previous_refresh_token_hash"],
            "previous_token_expires_at": row["previous_token_expires_at"],
            "scope": row["scope"],
            "resource": row["resource"],
            "access_token_expires_at": row["access_token_expires_at"],
            "refresh_token_expires_at": row["refresh_token_expires_at"],
            "revoked_at": row["revoked_at"],
            "created_at": row["created_at"],
        }


mcp_oauth_dao = McpOAuthDAO()
