#!/usr/bin/env python3
"""
Refresh System Gmail Credentials

This script helps you get a new refresh token for the system Gmail account
used to send invite emails to approved applicants.

Usage:
    1. Run this script: python scripts/refresh_system_gmail.py
    2. Open the URL in your browser (logged into the SYSTEM Gmail account)
    3. Complete the OAuth flow
    4. Paste the authorization code when prompted
    5. The script outputs the encrypted refresh token
    6. Update the GCP secret with the new value
"""

import os
import sys

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from dotenv import load_dotenv

load_dotenv()


def main():
    # Verify required env vars
    client_id = os.getenv("GMAIL_CLIENT_ID")
    client_secret = os.getenv("GMAIL_CLIENT_SECRET")
    encryption_key = os.getenv("TOKEN_ENCRYPTION_KEY")

    if not client_id or not client_secret:
        print("ERROR: GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET must be set in .env")
        sys.exit(1)

    if not encryption_key:
        print("ERROR: TOKEN_ENCRYPTION_KEY must be set in .env")
        sys.exit(1)

    # Build OAuth URL - use localhost redirect (must match GCP Console config)
    redirect_uri = os.getenv("GMAIL_REDIRECT_URI", "http://localhost:8000/api/gmail/callback")
    scope = "https://www.googleapis.com/auth/gmail.send https://www.googleapis.com/auth/gmail.readonly https://mail.google.com/"

    auth_url = (
        "https://accounts.google.com/o/oauth2/v2/auth?"
        f"client_id={client_id}&"
        f"redirect_uri={redirect_uri}&"
        "response_type=code&"
        f"scope={scope}&"
        "access_type=offline&"
        "prompt=consent"
    )

    print("\n" + "=" * 60)
    print("STEP 1: Open this URL in your browser")
    print("        (Make sure you're logged into the SYSTEM Gmail account)")
    print("=" * 60)
    print(f"\n{auth_url}\n")

    print("=" * 60)
    print("STEP 2: After authorizing, you'll be redirected to localhost.")
    print("        The page will error (server not running), but that's OK!")
    print("        Copy the 'code' parameter from the URL bar.")
    print("")
    print("        Example URL: http://localhost:8000/api/gmail/callback?code=4/0ABC...&state=...")
    print("        Copy just the code value (after 'code=' and before '&')")
    print("=" * 60)

    auth_code = input("\nAuthorization code: ").strip()

    if not auth_code:
        print("ERROR: No authorization code provided")
        sys.exit(1)

    # Exchange code for tokens
    import httpx

    print("\nExchanging code for tokens...")

    response = httpx.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "code": auth_code,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
        },
    )

    if response.status_code != 200:
        print(f"ERROR: Token exchange failed: {response.text}")
        sys.exit(1)

    tokens = response.json()

    if "refresh_token" not in tokens:
        print("ERROR: No refresh token in response. Make sure you used 'prompt=consent'")
        print(f"Response: {tokens}")
        sys.exit(1)

    refresh_token = tokens["refresh_token"]
    access_token = tokens["access_token"]

    # Encrypt the refresh token
    from cryptography.fernet import Fernet

    fernet = Fernet(encryption_key.encode())
    encrypted_refresh_token = fernet.encrypt(refresh_token.encode()).decode()

    # Get the email address
    profile_response = httpx.get(
        "https://www.googleapis.com/gmail/v1/users/me/profile",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    email = profile_response.json()["emailAddress"]

    print("\n" + "=" * 60)
    print("SUCCESS! Here are your new credentials:")
    print("=" * 60)
    print(f"\nEmail: {email}")
    print(f"\nEncrypted Refresh Token:\n{encrypted_refresh_token}")

    print("\n" + "=" * 60)
    print("STEP 3: Update the GCP secrets")
    print("=" * 60)
    print(f"""
Run these commands:

# Update the system Gmail email (if changed)
echo -n "{email}" | gcloud secrets versions add SYSTEM_GMAIL_EMAIL --data-file=- --project=melting-479219

# Update the encrypted refresh token
echo -n "{encrypted_refresh_token}" | gcloud secrets versions add SYSTEM_GMAIL_REFRESH_TOKEN_ENCRYPTED --data-file=- --project=melting-479219

# Verify the secrets were updated
gcloud secrets versions list SYSTEM_GMAIL_EMAIL --project=melting-479219
gcloud secrets versions list SYSTEM_GMAIL_REFRESH_TOKEN_ENCRYPTED --project=melting-479219
""")


if __name__ == "__main__":
    main()
