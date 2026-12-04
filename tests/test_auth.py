"""Pytest checks for auth.py (standard library only, no database needed)."""

from auth import hash_password, validate_password, validate_username, verify_password


def test_hash_and_verify_round_trip():
    stored = hash_password("secret123")
    assert stored != "secret123"
    assert verify_password("secret123", stored) is True
    assert verify_password("wrongpass", stored) is False


def test_same_password_gets_different_hashes():
    assert hash_password("secret123") != hash_password("secret123")


def test_corrupt_stored_value_fails():
    assert verify_password("secret123", "not-a-hash") is False
    assert verify_password("secret123", "") is False


def test_username_rules():
    assert validate_username("abdallah") is None
    assert validate_username("user_1-x.y") is None
    assert validate_username("ab") is not None  # too short
    assert validate_username("user name") is not None  # space not allowed
    assert validate_username("") is not None


def test_password_rules():
    assert validate_password("123456") is None
    assert validate_password("12345") is not None  # too short
    assert validate_password("") is not None
