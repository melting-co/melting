"""Gmail API wrapper - token management and email sending"""

from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger
from melting.core.utils.encryption import decrypt_token, encrypt_token


class GmailService:
    """Thin wrapper for Gmail API operations - token management and sending"""

    async def get_valid_access_token(self, user_id: str) -> str:
        """
        Get a valid Gmail access token, refreshing if needed.

        Args:
            user_id: User UUID

        Returns:
            Valid access token string

        Raises:
            ValidationException: If Gmail not connected
            SystemOperationException: If refresh fails
        """
        from melting.connectors.gmail_client import gmail_client
        from melting.core.dao.users_dao import users_dao

        credentials = await users_dao.get_gmail_credentials(user_id)
        if not credentials:
            raise ValidationException("Gmail not connected. Please connect your Gmail account first.")

        expires_at = credentials["expires_at"]
        now = datetime.now()

        # Check if token is expired or expiring within 5 minutes
        if expires_at and expires_at > now + timedelta(minutes=5):
            # Token is still valid
            return decrypt_token(credentials["access_token_encrypted"])

        # Token needs refresh
        app_logger.info(f"Refreshing Gmail access token for user: {user_id}")

        refresh_token = decrypt_token(credentials["refresh_token_encrypted"])
        new_tokens = await gmail_client.refresh_access_token(refresh_token)

        # Store refreshed token
        new_access_token_encrypted = encrypt_token(new_tokens["access_token"])
        await users_dao.update_gmail_access_token(
            user_id=user_id,
            access_token_encrypted=new_access_token_encrypted,
            expires_at=new_tokens["expires_at"]
        )

        return new_tokens["access_token"]

    async def get_gmail_email(self, user_id: str) -> Optional[str]:
        """Get connected Gmail email address."""
        from melting.core.dao.users_dao import users_dao
        credentials = await users_dao.get_gmail_credentials(user_id)
        return credentials["gmail_email"] if credentials else None

    async def send_email(
        self,
        access_token: str,
        from_email: str,
        to_email: str,
        subject: str,
        body: str
    ) -> Dict[str, Any]:
        """
        Send email via Gmail API.

        Args:
            access_token: Valid Gmail access token
            from_email: Sender email address
            to_email: Recipient email address
            subject: Email subject
            body: Email body (plain text)

        Returns:
            {"gmail_message_id": "...", "gmail_thread_id": "..."}
        """
        from melting.connectors.gmail_client import gmail_client

        return await gmail_client.send_email(
            access_token=access_token,
            to_email=to_email,
            subject=subject,
            body=body,
            from_email=from_email
        )


# Singleton instance
gmail_service = GmailService()
