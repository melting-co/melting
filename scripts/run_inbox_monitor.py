#!/usr/bin/env python
"""
Manual inbox monitoring script.

Run from project root:
    python scripts/run_inbox_monitor.py [--user-id USER_ID]

If no user_id is provided, scans all users with Gmail connected.
"""

import argparse
import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from melting.core.infrastructure.logging import app_logger
from melting.core.outreach.inbox_monitoring import inbox_monitoring
from melting.core.dao.users_dao import users_dao


async def scan_single_user(user_id: str) -> None:
    """Scan a single user's inbox."""
    print(f"\n=== Scanning inbox for user {user_id} ===\n")
    try:
        result = await inbox_monitoring.scan_user_inbox(user_id)
        print(f"\nResult: {result}")
        print(f"  Responses detected: {result['responses_detected']}")
    except Exception as e:
        print(f"\nError scanning user {user_id}: {e}")
        raise


async def debug_scan(user_id: str) -> None:
    """Debug scan to show what data exists."""
    from melting.core.dao.sequences_dao import sequences_dao
    from melting.core.dao.messages_dao import messages_dao
    from melting.core.dao.users_dao import users_dao
    from melting.core.dao.contacts_dao import contacts_dao
    from melting.connectors.gmail_client import gmail_client
    from melting.core.utils.encryption import decrypt_token

    print(f"\n=== DEBUG SCAN for user {user_id} ===\n")

    # 1. Check active enrollments
    active_enrollments = await sequences_dao.get_active_enrollments_for_user(user_id)
    print(f"1. Active enrollments: {len(active_enrollments)}")
    for e in active_enrollments[:10]:  # Show first 10
        print(f"   - {e['contact_email']} (status: {e['enrollment_status']}, contact_id: {e['contact_id']})")
    if len(active_enrollments) > 10:
        print(f"   ... and {len(active_enrollments) - 10} more")

    # Find adam@udxd.co specifically
    adam_enrollments = [e for e in active_enrollments if e["contact_email"] == "adam@udxd.co"]
    if adam_enrollments:
        print(f"\n   🔍 adam@udxd.co enrollment contact_id: {adam_enrollments[0]['contact_id']}")

    if not active_enrollments:
        print("   ❌ No active enrollments - inbox monitoring has nothing to check")
        return

    # 2. Check sent messages with thread IDs
    contact_ids = [e["contact_id"] for e in active_enrollments]
    contact_lookup = {e["contact_id"]: e for e in active_enrollments}

    # Debug type mismatch
    if active_enrollments:
        sample_enrollment_contact_id = active_enrollments[0]["contact_id"]
        print(f"\n   🔍 Type check:")
        print(f"      Enrollment contact_id type: {type(sample_enrollment_contact_id)} = {sample_enrollment_contact_id}")

    sent_messages = await messages_dao.get_sent_messages_with_thread_ids(user_id, contact_ids)
    print(f"\n2. Sent messages with gmail_thread_id: {len(sent_messages)}")

    if sent_messages:
        sample_msg_contact_id = sent_messages[0]["contact_id"]
        print(f"   🔍 Message contact_id type: {type(sample_msg_contact_id)} = {sample_msg_contact_id}")
        print(f"   🔍 Are they equal? {sample_enrollment_contact_id} == {sample_msg_contact_id} = {sample_enrollment_contact_id == sample_msg_contact_id}")
        print(f"   🔍 str() equal? {str(sample_enrollment_contact_id)} == {str(sample_msg_contact_id)} = {str(sample_enrollment_contact_id) == str(sample_msg_contact_id)}")

    # Build thread_to_enrollment like inbox_monitoring does
    thread_to_enrollment = {}
    for m in sent_messages:
        thread_id = m["gmail_thread_id"]
        contact_id = m["contact_id"]
        in_lookup = contact_id in contact_lookup
        print(f"   - To: {m['to_email']}, thread_id: {thread_id}, contact_id: {contact_id}, in_enrollment_lookup: {in_lookup}")
        if thread_id and contact_id and in_lookup:
            thread_to_enrollment[thread_id] = {
                "contact_id": contact_id,
                "enrollment": contact_lookup[contact_id],
            }

    print(f"\n   Thread to enrollment mapping: {len(thread_to_enrollment)} threads")
    our_thread_ids = set(thread_to_enrollment.keys())

    if not sent_messages:
        print("   ❌ No sent messages with thread IDs - can't match responses to threads")
        return

    # 3. Check Gmail inbox
    credentials = await users_dao.get_gmail_credentials(user_id)
    access_token = decrypt_token(credentials["access_token_encrypted"])

    print(f"\n3. Checking Gmail inbox (last 4h)...")
    inbox_messages = await gmail_client.list_messages(
        access_token=access_token,
        query="in:inbox newer_than:4h",
        max_results=50
    )
    print(f"   Found {len(inbox_messages)} messages in inbox (last 4h)")

    # Show thread IDs we're looking for vs what's in inbox
    # our_thread_ids already set from thread_to_enrollment above
    all_sent_thread_ids = {m["gmail_thread_id"] for m in sent_messages if m["gmail_thread_id"]}
    inbox_thread_ids = {m["threadId"] for m in inbox_messages}

    print(f"\n4. Thread matching:")
    print(f"   Our thread IDs (from enrollment-linked messages): {our_thread_ids}")
    print(f"   Inbox thread IDs: {inbox_thread_ids}")

    matching = our_thread_ids & inbox_thread_ids
    print(f"   Matching threads: {matching}")

    if not matching:
        # Check if any inbox thread matches sent messages but not enrollment-linked
        sent_but_not_enrolled = all_sent_thread_ids - our_thread_ids
        orphan_matches = inbox_thread_ids & sent_but_not_enrolled
        if orphan_matches:
            print(f"   ⚠️  Threads in inbox matching sent messages but NOT linked to enrollments: {orphan_matches}")

    # Show details for ALL inbox messages
    if inbox_messages:
        user_gmail = credentials["gmail_email"]
        print(f"\n5. Recent inbox messages (user gmail: {user_gmail}):")
        for msg_meta in inbox_messages[:10]:
            full_msg = await gmail_client.get_message(access_token, msg_meta["id"])
            headers = gmail_client.parse_message_headers(full_msg)
            from_addr = headers["from"]
            subject = headers["subject"]
            thread_id = msg_meta["threadId"]
            is_match = thread_id in our_thread_ids
            is_from_user = user_gmail.lower() in from_addr.lower()

            # Check if already recorded
            already_recorded = await messages_dao.has_received_message_by_gmail_id(
                user_id, msg_meta["id"]
            )

            print(f"   - From: {from_addr}")
            print(f"     Subject: {subject}")
            print(f"     Thread ID: {thread_id}")
            print(f"     Match: {is_match} | From user: {is_from_user} | Already recorded: {already_recorded}")
            if is_match and not is_from_user and not already_recorded:
                print(f"     ✅ Should be detected as response!")
            elif is_match and is_from_user:
                print(f"     ❌ Skipped: message is from the user (not a response)")
            elif is_match and already_recorded:
                print(f"     ❌ Skipped: already recorded in DB")


async def scan_all_users() -> None:
    """Scan all users with Gmail connected."""
    users = await users_dao.get_users_with_gmail_connected()
    print(f"\n=== Found {len(users)} users with Gmail connected ===\n")

    total_responses = 0
    for user in users:
        user_id = str(user["id"])
        email = user["email"]
        print(f"\n--- Scanning user: {email} ({user_id}) ---")
        try:
            result = await inbox_monitoring.scan_user_inbox(user_id)
            responses = result["responses_detected"]
            total_responses += responses
            print(f"  Responses detected: {responses}")
        except Exception as e:
            print(f"  Error: {e}")

    print(f"\n=== Total responses detected: {total_responses} ===\n")


async def main():
    parser = argparse.ArgumentParser(description="Run inbox monitoring")
    parser.add_argument("--user-id", "-u", help="Specific user ID to scan")
    parser.add_argument("--debug", "-d", action="store_true", help="Debug mode - show detailed info")
    args = parser.parse_args()

    if args.debug:
        # Debug mode - need user_id
        if args.user_id:
            await debug_scan(args.user_id)
        else:
            # Get first user with Gmail
            users = await users_dao.get_users_with_gmail_connected()
            if users:
                await debug_scan(str(users[0]["id"]))
            else:
                print("No users with Gmail connected")
    elif args.user_id:
        await scan_single_user(args.user_id)
    else:
        await scan_all_users()


if __name__ == "__main__":
    asyncio.run(main())
