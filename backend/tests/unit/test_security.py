from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_argon2_password_hashing_and_verification() -> None:
    raw = "UniversityAdmin@2026"
    hashed = hash_password(raw)

    assert hashed != raw
    assert hashed.startswith("$argon2")
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_jwt_create_and_decode() -> None:
    token = create_access_token(subject="user-123", role="HOD")
    payload = decode_access_token(token)

    assert payload["sub"] == "user-123"
    assert payload["role"] == "HOD"
    assert "exp" in payload
