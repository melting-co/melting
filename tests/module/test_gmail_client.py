"""Module tests for GmailClient

Tests Gmail OAuth flow, email sending, and message parsing.
All HTTP calls are mocked - no real Gmail API calls.
"""
import base64
import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

from melting.connectors.gmail_client import GmailClient
from melting.core.exceptions import SystemOperationException


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture(autouse=True)
def gmail_env_vars(monkeypatch):
    """Set required Gmail environment variables for all tests"""
    monkeypatch.setenv("GMAIL_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("GMAIL_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv("GMAIL_REDIRECT_URI", "http://localhost:3000/callback")


@pytest.fixture
def gmail_client():
    """Create GmailClient instance for testing"""
    return GmailClient()


# =============================================================================
# OAuth Tests
# =============================================================================

def test_get_authorization_url(gmail_client):
    """Test OAuth URL generation contains correct parameters"""
    # Arrange
    state = "user-123-csrf-token"

    # Act
    url = gmail_client.get_authorization_url(state)

    # Assert
    assert "accounts.google.com/o/oauth2/v2/auth" in url
    assert "client_id=test-client-id" in url
    assert "redirect_uri=http" in url  # URL encoded
    assert "state=user-123-csrf-token" in url
    assert "access_type=offline" in url
    assert "scope=" in url


def test_get_authorization_url_with_empty_state(gmail_client):
    """Test OAuth URL generation handles empty state parameter"""
    # Arrange
    state = ""

    # Act
    url = gmail_client.get_authorization_url(state)

    # Assert
    assert "accounts.google.com/o/oauth2/v2/auth" in url
    assert "state=" in url  # State parameter exists but is empty
    assert "client_id=test-client-id" in url


@pytest.mark.asyncio
async def test_exchange_code_for_tokens_success(gmail_client):
    """Test successful OAuth code exchange returns tokens and email"""
    # Arrange
    mock_token_response = MagicMock()
    mock_token_response.status_code = 200
    mock_token_response.json.return_value = {
        "access_token": "test-access-token",
        "refresh_token": "test-refresh-token",
        "expires_in": 3600
    }

    mock_profile_response = MagicMock()
    mock_profile_response.status_code = 200
    mock_profile_response.json.return_value = {"emailAddress": "user@gmail.com"}

    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_token_response
        mock_client.get.return_value = mock_profile_response
        mock_client_class.return_value.__aenter__.return_value = mock_client

        # Act
        result = await gmail_client.exchange_code_for_tokens("auth-code-123")

        # Assert
        assert result["access_token"] == "test-access-token"
        assert result["refresh_token"] == "test-refresh-token"
        assert result["email"] == "user@gmail.com"
        assert isinstance(result["expires_at"], datetime)
        mock_client.post.assert_called_once()


@pytest.mark.asyncio
async def test_exchange_code_for_tokens_failure(gmail_client):
    """Test that failed code exchange raises SystemOperationException"""
    # Arrange
    mock_response = MagicMock()
    mock_response.status_code = 400
    mock_response.text = "invalid_grant"

    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client_class.return_value.__aenter__.return_value = mock_client

        # Act & Assert
        with pytest.raises(SystemOperationException, match="Failed to connect Gmail"):
            await gmail_client.exchange_code_for_tokens("invalid-code")


@pytest.mark.asyncio
async def test_exchange_code_for_tokens_timeout(gmail_client):
    """Test timeout during code exchange raises SystemOperationException"""
    # Arrange
    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client.post.side_effect = httpx.TimeoutException("Connection timed out")
        mock_client_class.return_value.__aenter__.return_value = mock_client

        # Act & Assert
        with pytest.raises(SystemOperationException, match="timed out"):
            await gmail_client.exchange_code_for_tokens("auth-code")


@pytest.mark.asyncio
async def test_refresh_access_token_success(gmail_client):
    """Test successful token refresh returns new access token"""
    # Arrange
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "access_token": "new-access-token",
        "expires_in": 3600
    }

    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client_class.return_value.__aenter__.return_value = mock_client

        # Act
        result = await gmail_client.refresh_access_token("refresh-token-123")

        # Assert
        assert result["access_token"] == "new-access-token"
        assert isinstance(result["expires_at"], datetime)
        mock_client.post.assert_called_once()


@pytest.mark.asyncio
async def test_refresh_access_token_failure(gmail_client):
    """Test refresh failure raises SystemOperationException"""
    # Arrange
    mock_response = MagicMock()
    mock_response.status_code = 401
    mock_response.text = "invalid_token"

    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client_class.return_value.__aenter__.return_value = mock_client

        # Act & Assert
        with pytest.raises(SystemOperationException, match="Failed to refresh"):
            await gmail_client.refresh_access_token("invalid-refresh-token")


@pytest.mark.asyncio
async def test_refresh_access_token_timeout(gmail_client):
    """Test timeout during refresh raises SystemOperationException"""
    # Arrange
    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client.post.side_effect = httpx.TimeoutException("Timeout")
        mock_client_class.return_value.__aenter__.return_value = mock_client

        # Act & Assert
        with pytest.raises(SystemOperationException, match="timed out"):
            await gmail_client.refresh_access_token("refresh-token")


# =============================================================================
# Email Sending Tests
# =============================================================================

@pytest.mark.asyncio
async def test_send_email_success(gmail_client):
    """Test successful email sending returns message ID and thread ID"""
    # Arrange
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "id": "msg-123",
        "threadId": "thread-456",
        "labelIds": ["SENT"]
    }

    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client_class.return_value.__aenter__.return_value = mock_client

        # Act
        result = await gmail_client.send_email(
            access_token="valid-token",
            to_email="recipient@example.com",
            subject="Test Subject",
            body="Test body",
            from_email="sender@gmail.com"
        )

        # Assert
        assert result["gmail_message_id"] == "msg-123"
        assert result["gmail_thread_id"] == "thread-456"
        assert "SENT" in result["labels"]


@pytest.mark.asyncio
async def test_send_email_auth_expired(gmail_client):
    """Test 401 response raises SystemOperationException for expired token"""
    # Arrange
    mock_response = MagicMock()
    mock_response.status_code = 401

    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client_class.return_value.__aenter__.return_value = mock_client

        # Act & Assert
        with pytest.raises(SystemOperationException, match="expired or invalid"):
            await gmail_client.send_email(
                access_token="expired-token",
                to_email="recipient@example.com",
                subject="Test",
                body="Test",
                from_email="sender@gmail.com"
            )


@pytest.mark.asyncio
async def test_send_email_permission_denied(gmail_client):
    """Test 403 response raises SystemOperationException for permission error"""
    # Arrange
    mock_response = MagicMock()
    mock_response.status_code = 403
    mock_response.text = "insufficient permissions"

    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client_class.return_value.__aenter__.return_value = mock_client

        # Act & Assert
        with pytest.raises(SystemOperationException, match="permission denied"):
            await gmail_client.send_email(
                access_token="valid-token",
                to_email="recipient@example.com",
                subject="Test",
                body="Test",
                from_email="sender@gmail.com"
            )


@pytest.mark.asyncio
async def test_send_email_timeout(gmail_client):
    """Test timeout during send raises SystemOperationException"""
    # Arrange
    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client.post.side_effect = httpx.TimeoutException("Timeout")
        mock_client_class.return_value.__aenter__.return_value = mock_client

        # Act & Assert
        with pytest.raises(SystemOperationException, match="timed out"):
            await gmail_client.send_email(
                access_token="valid-token",
                to_email="recipient@example.com",
                subject="Test",
                body="Test",
                from_email="sender@gmail.com"
            )


# =============================================================================
# Email Reading Tests
# =============================================================================

@pytest.mark.asyncio
async def test_list_messages_success(gmail_client):
    """Test listing messages returns message metadata list"""
    # Arrange
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "messages": [
            {"id": "msg-1", "threadId": "thread-1"},
            {"id": "msg-2", "threadId": "thread-2"}
        ]
    }

    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response
        mock_client_class.return_value.__aenter__.return_value = mock_client

        # Act
        result = await gmail_client.list_messages(
            access_token="valid-token",
            query="from:test@example.com"
        )

        # Assert
        assert len(result) == 2
        assert result[0]["id"] == "msg-1"
        assert result[1]["id"] == "msg-2"


@pytest.mark.asyncio
async def test_list_messages_auth_expired(gmail_client):
    """Test 401 response when listing messages raises SystemOperationException"""
    # Arrange
    mock_response = MagicMock()
    mock_response.status_code = 401

    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response
        mock_client_class.return_value.__aenter__.return_value = mock_client

        # Act & Assert
        with pytest.raises(SystemOperationException, match="expired or invalid"):
            await gmail_client.list_messages(
                access_token="expired-token",
                query="from:test@example.com"
            )


@pytest.mark.asyncio
async def test_get_message_success(gmail_client):
    """Test getting single message returns full message data"""
    # Arrange
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "id": "msg-123",
        "threadId": "thread-456",
        "payload": {
            "headers": [
                {"name": "From", "value": "sender@example.com"},
                {"name": "Subject", "value": "Test Subject"}
            ]
        }
    }

    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response
        mock_client_class.return_value.__aenter__.return_value = mock_client

        # Act
        result = await gmail_client.get_message(
            access_token="valid-token",
            message_id="msg-123"
        )

        # Assert
        assert result["id"] == "msg-123"
        assert "payload" in result


@pytest.mark.asyncio
async def test_get_message_not_found(gmail_client):
    """Test 404 response when message not found raises SystemOperationException"""
    # Arrange
    mock_response = MagicMock()
    mock_response.status_code = 404

    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response
        mock_client_class.return_value.__aenter__.return_value = mock_client

        # Act & Assert
        with pytest.raises(SystemOperationException, match="not found"):
            await gmail_client.get_message(
                access_token="valid-token",
                message_id="nonexistent-msg"
            )


# =============================================================================
# Parsing Tests (Synchronous - no mocking needed)
# =============================================================================

def test_parse_message_headers(gmail_client):
    """Test header extraction from Gmail message payload"""
    # Arrange
    message = {
        "payload": {
            "headers": [
                {"name": "From", "value": "sender@example.com"},
                {"name": "To", "value": "recipient@example.com"},
                {"name": "Subject", "value": "Test Subject"},
                {"name": "Date", "value": "Mon, 1 Dec 2025 10:00:00 -0800"},
                {"name": "X-Custom", "value": "ignored"}  # Not extracted
            ]
        }
    }

    # Act
    headers = gmail_client.parse_message_headers(message)

    # Assert
    assert headers["from"] == "sender@example.com"
    assert headers["to"] == "recipient@example.com"
    assert headers["subject"] == "Test Subject"
    assert headers["date"] == "Mon, 1 Dec 2025 10:00:00 -0800"
    assert "x-custom" not in headers


def test_parse_message_body_simple(gmail_client):
    """Test body extraction from simple (non-multipart) message"""
    # Arrange
    body_text = "Hello, this is the email body."
    encoded_body = base64.urlsafe_b64encode(body_text.encode()).decode()

    message = {
        "payload": {
            "body": {
                "data": encoded_body
            }
        }
    }

    # Act
    body = gmail_client.parse_message_body(message)

    # Assert
    assert body == "Hello, this is the email body."


def test_parse_message_body_multipart(gmail_client):
    """Test body extraction from multipart message with text/plain part"""
    # Arrange
    body_text = "Plain text content"
    encoded_body = base64.urlsafe_b64encode(body_text.encode()).decode()

    message = {
        "payload": {
            "parts": [
                {
                    "mimeType": "text/html",
                    "body": {"data": base64.urlsafe_b64encode(b"html content").decode()}
                },
                {
                    "mimeType": "text/plain",
                    "body": {"data": encoded_body}
                }
            ]
        }
    }

    # Act
    body = gmail_client.parse_message_body(message)

    # Assert
    assert body == "Plain text content"


def test_parse_message_body_empty(gmail_client):
    """Test empty body returned when no content found"""
    # Arrange
    message = {
        "payload": {}
    }

    # Act
    body = gmail_client.parse_message_body(message)

    # Assert
    assert body == ""
