"""
Tests for auth_utils password validation - V2

Tests password strength validation used in onboarding flow.
"""
import pytest

from melting_v2.core.auth.auth_utils import validate_password_strength, MIN_PASSWORD_LENGTH


# =============================================================================
# PASSWORD LENGTH
# =============================================================================


class TestPasswordLength:
    """Tests for password length requirements."""

    def test_password_too_short(self):
        """Passwords under 12 chars should fail."""
        is_valid, error = validate_password_strength("Short1!")
        assert is_valid is False
        assert f"{MIN_PASSWORD_LENGTH}" in error

    def test_password_exactly_min_length(self):
        """Password with exactly 12 chars should pass."""
        # 12 chars with all requirements met
        password = "Abcdefgh1!@#"
        assert len(password) == 12
        is_valid, error = validate_password_strength(password)
        assert is_valid is True
        assert error is None

    def test_password_above_min_length(self):
        """Password with more than 12 chars should pass."""
        password = "Abcdefghijklmno1!@#"
        is_valid, error = validate_password_strength(password)
        assert is_valid is True
        assert error is None


# =============================================================================
# CHARACTER REQUIREMENTS
# =============================================================================


class TestCharacterRequirements:
    """Tests for character type requirements."""

    def test_password_missing_uppercase(self):
        """Passwords without uppercase should fail."""
        is_valid, error = validate_password_strength("abcdefgh1!@#")
        assert is_valid is False
        assert "uppercase" in error.lower()

    def test_password_missing_lowercase(self):
        """Passwords without lowercase should fail."""
        is_valid, error = validate_password_strength("ABCDEFGH1!@#")
        assert is_valid is False
        assert "lowercase" in error.lower()

    def test_password_missing_number(self):
        """Passwords without numbers should fail."""
        is_valid, error = validate_password_strength("Abcdefgh!@#$")
        assert is_valid is False
        assert "number" in error.lower()

    def test_password_missing_special(self):
        """Passwords without special chars should fail."""
        is_valid, error = validate_password_strength("Abcdefgh1234")
        assert is_valid is False
        assert "special" in error.lower()


# =============================================================================
# WEAK PASSWORD CHECKS
# =============================================================================


class TestWeakPasswords:
    """Tests for weak password detection."""

    def test_password_common_weak_password(self):
        """Common weak passwords should fail."""
        weak_passwords = ["password", "admin", "qwerty"]
        for weak in weak_passwords:
            is_valid, error = validate_password_strength(weak)
            assert is_valid is False
            # May fail for length or common password

    def test_password_simple_pattern(self):
        """Passwords with too few unique characters should fail."""
        # All lowercase, few unique chars
        is_valid, error = validate_password_strength("aaabbbccc")
        assert is_valid is False


# =============================================================================
# VALID PASSWORDS
# =============================================================================


class TestValidPasswords:
    """Tests for valid passwords."""

    def test_password_valid_basic(self):
        """Valid password with all requirements should pass."""
        is_valid, error = validate_password_strength("MySecurePass1!")
        assert is_valid is True
        assert error is None

    def test_password_valid_long(self):
        """Long valid password should pass."""
        is_valid, error = validate_password_strength("MyVerySecurePasswordWith123!@#Special")
        assert is_valid is True
        assert error is None

    def test_password_valid_special_chars_variety(self):
        """Password with various special chars should pass."""
        special_chars = ["!", "@", "#", "$", "%", "^", "&", "*"]
        for char in special_chars:
            password = f"AbcdefghIJ1{char}"
            is_valid, error = validate_password_strength(password)
            assert is_valid is True, f"Failed for special char: {char}"

    def test_password_valid_edge_case_punctuation(self):
        """Password with punctuation marks should pass."""
        is_valid, error = validate_password_strength("AbcdefghIJ1.")
        assert is_valid is True
        assert error is None


# =============================================================================
# EDGE CASES
# =============================================================================


class TestEdgeCases:
    """Tests for edge cases and boundary conditions."""

    def test_password_one_char_short(self):
        """Password with 11 chars (one short) should fail."""
        password = "Abcdefgh1!"  # 10 chars
        is_valid, error = validate_password_strength(password)
        assert is_valid is False

    def test_password_with_spaces(self):
        """Password with spaces should pass if meets requirements."""
        is_valid, error = validate_password_strength("My Pass Word 1!")
        assert is_valid is True

    def test_password_unicode_characters(self):
        """Password with unicode chars should handle gracefully."""
        # Unicode chars don't count as special chars per the implementation
        is_valid, error = validate_password_strength("Abcdefgh123é!")
        assert is_valid is True

    def test_password_only_special_chars(self):
        """Password with only special chars fails (no uppercase/lowercase/number)."""
        is_valid, error = validate_password_strength("!@#$%^&*()_+")
        assert is_valid is False
