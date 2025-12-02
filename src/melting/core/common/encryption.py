"""
Encryption utilities for sensitive data at rest.

This module provides Fernet symmetric encryption for OAuth tokens
and other sensitive data stored in the database.
"""

import os

from cryptography.fernet import Fernet


def get_fernet() -> Fernet:
    """
    Get Fernet cipher instance using the encryption key from environment.

    Returns:
        Fernet cipher instance

    Raises:
        KeyError: If TOKEN_ENCRYPTION_KEY is not set in environment
        ValueError: If the key is invalid
    """
    key = os.environ["TOKEN_ENCRYPTION_KEY"]
    return Fernet(key.encode())


def encrypt_token(plaintext: str) -> bytes:
    """
    Encrypt a plaintext string.

    Args:
        plaintext: The string to encrypt

    Returns:
        Encrypted bytes (suitable for BYTEA column)
    """
    return get_fernet().encrypt(plaintext.encode())


def decrypt_token(ciphertext: bytes) -> str:
    """
    Decrypt encrypted bytes back to plaintext string.

    Args:
        ciphertext: The encrypted bytes

    Returns:
        Decrypted plaintext string
    """
    return get_fernet().decrypt(ciphertext).decode()
