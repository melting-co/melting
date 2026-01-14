#!/usr/bin/env python3
"""
Generate System Gmail Refresh Token

This script runs a local OAuth flow to obtain a refresh token for the
system Gmail account used for password reset and invite emails.

Usage:
    1. STOP the dev server first (this script uses port 8000)

    2. Ensure these env vars are set (or in .env):
       - GMAIL_CLIENT_ID
       - GMAIL_CLIENT_SECRET
       - TOKEN_ENCRYPTION_KEY

    3. Run the script:
       python scripts/generate_system_gmail_token.py

    4. Complete the OAuth flow in your browser

    5. Copy the output values to your .env file:
       - SYSTEM_GMAIL_EMAIL
       - SYSTEM_GMAIL_REFRESH_TOKEN_ENCRYPTED

Note: Use the Gmail account you want as the "system" sender for
password resets and invite emails.
"""

import asyncio
import os
import sys
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlencode, urlparse
import threading

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

# Load .env file if present
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))
except ImportError:
    print("Note: python-dotenv not installed, using existing environment variables")

import httpx
from cryptography.fernet import Fernet


# OAuth configuration
OAUTH_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
GMAIL_API_URL = "https://gmail.googleapis.com/gmail/v1"
REDIRECT_URI = "http://localhost:8000/api/gmail/callback"
SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/userinfo.email",
]


class OAuthCallbackHandler(BaseHTTPRequestHandler):
    """Handle OAuth callback from Google"""

    auth_code = None
    error = None

    def do_GET(self):
        """Handle GET request (OAuth callback)"""
        parsed = urlparse(self.path)

        if parsed.path == "/api/gmail/callback":
            params = parse_qs(parsed.query)

            if "code" in params:
                OAuthCallbackHandler.auth_code = params["code"][0]
                self.send_response(200)
                self.send_header("Content-type", "text/html")
                self.end_headers()
                self.wfile.write(b"""
                    <html>
                    <body style="font-family: sans-serif; text-align: center; padding: 50px;">
                        <h1>Authorization Successful!</h1>
                        <p>You can close this window and return to the terminal.</p>
                    </body>
                    </html>
                """)
            elif "error" in params:
                OAuthCallbackHandler.error = params.get("error_description", params["error"])[0]
                self.send_response(400)
                self.send_header("Content-type", "text/html")
                self.end_headers()
                self.wfile.write(f"""
                    <html>
                    <body style="font-family: sans-serif; text-align: center; padding: 50px;">
                        <h1>Authorization Failed</h1>
                        <p>Error: {OAuthCallbackHandler.error}</p>
                    </body>
                    </html>
                """.encode())
            else:
                self.send_response(400)
                self.send_header("Content-type", "text/html")
                self.end_headers()
                self.wfile.write(b"Invalid callback")
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        """Suppress logging"""
        pass


def get_authorization_url(client_id: str) -> str:
    """Generate OAuth authorization URL"""
    params = {
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "prompt": "consent",  # Force consent to get refresh token
    }
    return f"{OAUTH_AUTH_URL}?{urlencode(params)}"


async def exchange_code_for_tokens(client_id: str, client_secret: str, code: str) -> dict:
    """Exchange authorization code for tokens"""
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            OAUTH_TOKEN_URL,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": REDIRECT_URI,
            },
        )

        if response.status_code != 200:
            raise Exception(f"Token exchange failed: {response.text}")

        return response.json()


async def get_user_email(access_token: str) -> str:
    """Get user's email address from Gmail API"""
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            f"{GMAIL_API_URL}/users/me/profile",
            headers={"Authorization": f"Bearer {access_token}"},
        )

        if response.status_code != 200:
            raise Exception(f"Failed to get email: {response.text}")

        return response.json()["emailAddress"]


def encrypt_token(plaintext: str, encryption_key: str) -> str:
    """Encrypt a token using Fernet"""
    fernet = Fernet(encryption_key.encode())
    encrypted = fernet.encrypt(plaintext.encode())
    return encrypted.decode()  # Return as string for .env file


async def main():
    print("\n" + "=" * 60)
    print("  System Gmail Token Generator")
    print("=" * 60 + "\n")

    # Check required environment variables
    client_id = os.getenv("GMAIL_CLIENT_ID")
    client_secret = os.getenv("GMAIL_CLIENT_SECRET")
    encryption_key = os.getenv("TOKEN_ENCRYPTION_KEY")

    missing = []
    if not client_id:
        missing.append("GMAIL_CLIENT_ID")
    if not client_secret:
        missing.append("GMAIL_CLIENT_SECRET")
    if not encryption_key:
        missing.append("TOKEN_ENCRYPTION_KEY")

    if missing:
        print("ERROR: Missing required environment variables:")
        for var in missing:
            print(f"  - {var}")
        print("\nPlease set these in your .env file or environment.")
        sys.exit(1)

    # Start local server for OAuth callback
    server = HTTPServer(("localhost", 8000), OAuthCallbackHandler)
    server_thread = threading.Thread(target=server.handle_request)
    server_thread.start()

    # Generate and open authorization URL
    auth_url = get_authorization_url(client_id)

    print("Opening browser for Google OAuth...")
    print(f"\nIf browser doesn't open, visit this URL:\n{auth_url}\n")

    webbrowser.open(auth_url)

    # Wait for callback
    print("Waiting for authorization...")
    server_thread.join(timeout=300)  # 5 minute timeout

    if OAuthCallbackHandler.error:
        print(f"\nERROR: Authorization failed: {OAuthCallbackHandler.error}")
        sys.exit(1)

    if not OAuthCallbackHandler.auth_code:
        print("\nERROR: No authorization code received (timeout or error)")
        sys.exit(1)

    print("Authorization code received!")

    # Exchange code for tokens
    print("Exchanging code for tokens...")
    try:
        tokens = await exchange_code_for_tokens(
            client_id,
            client_secret,
            OAuthCallbackHandler.auth_code
        )
    except Exception as e:
        print(f"\nERROR: {e}")
        sys.exit(1)

    if "refresh_token" not in tokens:
        print("\nERROR: No refresh token received.")
        print("This usually means the account has already granted access.")
        print("To fix: Go to https://myaccount.google.com/permissions")
        print("Remove access for your app, then run this script again.")
        sys.exit(1)

    # Get user's email
    print("Getting account email...")
    try:
        email = await get_user_email(tokens["access_token"])
    except Exception as e:
        print(f"\nERROR: {e}")
        sys.exit(1)

    # Encrypt the refresh token
    print("Encrypting refresh token...")
    encrypted_token = encrypt_token(tokens["refresh_token"], encryption_key)

    # Output results
    print("\n" + "=" * 60)
    print("  SUCCESS! Add these to your .env file:")
    print("=" * 60 + "\n")

    print(f"SYSTEM_GMAIL_EMAIL={email}")
    print(f"SYSTEM_GMAIL_REFRESH_TOKEN_ENCRYPTED={encrypted_token}")

    print("\n" + "-" * 60)
    print("Note: The refresh token is encrypted with your TOKEN_ENCRYPTION_KEY.")
    print("If you change that key, you'll need to regenerate this token.")
    print("-" * 60 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
