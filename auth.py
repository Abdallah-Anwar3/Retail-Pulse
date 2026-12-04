"""RetailPulse: user accounts for the login page (standard library only).

Passwords are never stored in plain text. Each password is stored as
``salt_hex$hash_hex`` where the hash is SHA-256(salt + password).
The salt is a fresh 16 random bytes per user, so two users with the same
password still have different stored values.

This module has no third-party imports, so it can be tested without
SQL Server, Streamlit or pyodbc.
"""

import hashlib
import hmac
import os
import re

_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.\-]{3,50}$")
_MIN_PASSWORD_LENGTH = 6


def validate_username(username):
    """Return an error message string, or None when the username is valid."""
    username = (username or "").strip()
    if not username:
        return "Username is required."
    if not _USERNAME_RE.match(username):
        return (
            "Username must be 3-50 characters: letters, digits, dot, "
            "underscore or hyphen only."
        )
    return None


def validate_password(password):
    """Return an error message string, or None when the password is valid."""
    if not password or len(password) < _MIN_PASSWORD_LENGTH:
        return "Password must be at least 6 characters."
    return None


def hash_password(password):
    """Hash a plain-text password into a ``salt$hash`` hex string."""
    salt = os.urandom(16)
    digest = hashlib.sha256(salt + password.encode("utf-8")).hexdigest()
    return salt.hex() + "$" + digest


def verify_password(password, stored):
    """Check a plain-text password against a stored ``salt$hash`` value."""
    try:
        salt_hex, expected = stored.split("$", 1)
        salt = bytes.fromhex(salt_hex)
    except (ValueError, AttributeError):
        return False
    digest = hashlib.sha256(salt + password.encode("utf-8")).hexdigest()
    return hmac.compare_digest(digest, expected)
