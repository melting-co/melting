"""Module tests for Encryption Utility"""

import os
import pytest
from unittest.mock import patch

from cryptography.fernet import Fernet


class TestEncryption:
    """Tests for encryption utility functions"""

    @pytest.fixture(autouse=True)
    def setup_encryption_key(self):
        """Set up a valid encryption key for tests"""
        # Generate a valid Fernet key for testing
        self.test_key = Fernet.generate_key().decode()
        with patch.dict(os.environ, {"TOKEN_ENCRYPTION_KEY": self.test_key}):
            yield

    def test_encrypt_decrypt_roundtrip(self):
        """Test that encrypt followed by decrypt returns original value"""
        from melting.core.common.encryption import encrypt_token, decrypt_token

        original = "test_access_token_12345"
        encrypted = encrypt_token(original)
        decrypted = decrypt_token(encrypted)

        assert decrypted == original

    def test_encrypt_returns_bytes(self):
        """Test that encrypt_token returns bytes (for BYTEA column)"""
        from melting.core.common.encryption import encrypt_token

        encrypted = encrypt_token("test_token")

        assert isinstance(encrypted, bytes)

    def test_decrypt_returns_string(self):
        """Test that decrypt_token returns string"""
        from melting.core.common.encryption import encrypt_token, decrypt_token

        encrypted = encrypt_token("test_token")
        decrypted = decrypt_token(encrypted)

        assert isinstance(decrypted, str)

    def test_encrypt_produces_different_ciphertext_each_time(self):
        """Test that encrypting the same value produces different ciphertext (due to IV)"""
        from melting.core.common.encryption import encrypt_token

        original = "same_token"
        encrypted1 = encrypt_token(original)
        encrypted2 = encrypt_token(original)

        # Fernet uses random IV, so ciphertexts should differ
        assert encrypted1 != encrypted2

    def test_encrypt_empty_string(self):
        """Test encrypting empty string"""
        from melting.core.common.encryption import encrypt_token, decrypt_token

        original = ""
        encrypted = encrypt_token(original)
        decrypted = decrypt_token(encrypted)

        assert decrypted == original

    def test_encrypt_long_token(self):
        """Test encrypting a long token (like OAuth access tokens)"""
        from melting.core.common.encryption import encrypt_token, decrypt_token

        # Simulate a long OAuth access token
        original = "ya29." + "a" * 200
        encrypted = encrypt_token(original)
        decrypted = decrypt_token(encrypted)

        assert decrypted == original

    def test_encrypt_special_characters(self):
        """Test encrypting tokens with special characters"""
        from melting.core.common.encryption import encrypt_token, decrypt_token

        original = "token/with+special=chars&more%stuff"
        encrypted = encrypt_token(original)
        decrypted = decrypt_token(encrypted)

        assert decrypted == original


class TestEncryptionMissingKey:
    """Tests for encryption behavior when key is missing"""

    def test_encrypt_fails_fast_without_key(self):
        """Test that encrypt_token fails fast when TOKEN_ENCRYPTION_KEY is not set"""
        # Remove the key from environment
        env_without_key = {k: v for k, v in os.environ.items() if k != "TOKEN_ENCRYPTION_KEY"}

        with patch.dict(os.environ, env_without_key, clear=True):
            # Need to reimport to get fresh module state
            import importlib
            import melting.core.common.encryption as encryption_module
            importlib.reload(encryption_module)

            with pytest.raises(KeyError):
                encryption_module.encrypt_token("test")

    def test_decrypt_fails_fast_without_key(self):
        """Test that decrypt_token fails fast when TOKEN_ENCRYPTION_KEY is not set"""
        env_without_key = {k: v for k, v in os.environ.items() if k != "TOKEN_ENCRYPTION_KEY"}

        with patch.dict(os.environ, env_without_key, clear=True):
            import importlib
            import melting.core.common.encryption as encryption_module
            importlib.reload(encryption_module)

            with pytest.raises(KeyError):
                encryption_module.decrypt_token(b"fake_ciphertext")


class TestEncryptionInvalidKey:
    """Tests for encryption behavior with invalid key"""

    def test_encrypt_fails_with_invalid_key(self):
        """Test that encrypt_token fails with invalid Fernet key"""
        with patch.dict(os.environ, {"TOKEN_ENCRYPTION_KEY": "invalid_key_not_base64"}):
            import importlib
            import melting.core.common.encryption as encryption_module
            importlib.reload(encryption_module)

            with pytest.raises(ValueError):
                encryption_module.encrypt_token("test")

    def test_decrypt_fails_with_wrong_key(self):
        """Test that decrypt_token fails when using wrong key"""
        from melting.core.common.encryption import encrypt_token

        # Encrypt with current key
        encrypted = encrypt_token("secret_data")

        # Try to decrypt with different key
        different_key = Fernet.generate_key().decode()
        with patch.dict(os.environ, {"TOKEN_ENCRYPTION_KEY": different_key}):
            import importlib
            import melting.core.common.encryption as encryption_module
            importlib.reload(encryption_module)

            from cryptography.fernet import InvalidToken
            with pytest.raises(InvalidToken):
                encryption_module.decrypt_token(encrypted)
