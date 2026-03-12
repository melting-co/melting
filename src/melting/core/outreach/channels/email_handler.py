"""EmailChannelHandler — Gmail implementation of ChannelHandler protocol."""

from typing import Optional

from melting.connectors.gmail_client import gmail_client
from melting.core.outreach.channels.protocol import (
    Attachment,
    InboundMessage,
    SendResult,
)
from melting.core.user_manager import user_manager

# How far back to look when polling for replies. If polling lapses beyond
# this window (e.g., service downtime), responses may be missed.
POLL_WINDOW_HOURS = 24


class EmailChannelHandler:
    """Gmail implementation of ChannelHandler."""

    async def check_auth(self, user_id: str) -> bool:
        await user_manager.get_valid_gmail_credentials(user_id)
        return True

    async def send(
        self,
        user_id: str,
        to: str,
        subject: Optional[str],
        body: str,
        thread_id: Optional[str] = None,
        attachments: Optional[list[Attachment]] = None,
    ) -> SendResult:
        access_token, from_email = await user_manager.get_valid_gmail_credentials(user_id)

        gmail_attachments = None
        if attachments:
            gmail_attachments = [
                {"filename": a.filename, "data": a.data, "content_type": a.content_type}
                for a in attachments
            ]

        result = await gmail_client.send_email(
            access_token=access_token,
            to_email=to,
            subject=subject or "",
            body=body,
            from_email=from_email,
            thread_id=thread_id,
            attachments=gmail_attachments,
        )

        return SendResult(
            external_message_id=result["gmail_message_id"],
            external_thread_id=result["gmail_thread_id"],
        )

    async def poll_inbox(
        self,
        user_id: str,
        thread_ids: list[str],
    ) -> list[InboundMessage]:
        access_token, user_email = await user_manager.get_valid_gmail_credentials(user_id)

        messages = await gmail_client.list_messages(
            access_token=access_token,
            query=f"in:inbox newer_than:{POLL_WINDOW_HOURS}h",
            max_results=200,
        )

        thread_set = set(thread_ids)
        results = []

        for msg_meta in messages:
            if msg_meta["threadId"] not in thread_set:
                continue

            full_msg = await gmail_client.get_message(access_token, msg_meta["id"])
            headers = gmail_client.parse_message_headers(full_msg)

            if user_email.lower() in headers["from"].lower():
                continue

            results.append(InboundMessage(
                external_message_id=msg_meta["id"],
                external_thread_id=msg_meta["threadId"],
                from_address=headers["from"],
                subject=headers["subject"],
                body=gmail_client.parse_message_body(full_msg)[:5000],
            ))

        return results
