"""Tests for user registration, login, JWT verification, and RAG settings."""

from app.core.security import create_access_token, decode_access_token, hash_password, verify_password


def test_password_hashing_and_jwt_roundtrip():
    hashed = hash_password("SuperSecure123!")
    assert hashed != "SuperSecure123!"
    assert verify_password("SuperSecure123!", hashed) is True
    assert verify_password("WrongPassword", hashed) is False

    token = create_access_token(subject="user-123", extra_claims={"email": "a@b.com"})
    decoded = decode_access_token(token)
    assert decoded is not None
    assert decoded["sub"] == "user-123"
    assert decoded["email"] == "a@b.com"
    assert decode_access_token("not-a-valid-jwt") is None


def test_register_login_and_settings_flow(test_env):
    client = test_env["client"]

    # Register
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice Mercer",
            "email": "alice@enterprise.com",
            "password": "StrongPassword!1",
            "organization": "Meridian Legal",
        },
    )
    assert reg.status_code == 201, reg.text
    data = reg.json()
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "alice@enterprise.com"
    token = data["access_token"]

    # Duplicate registration fails with 409
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice Duplicate",
            "email": "alice@enterprise.com",
            "password": "StrongPassword!1",
        },
    )
    assert dup.status_code == 409

    # Login with valid credentials
    login_ok = client.post(
        "/api/auth/login",
        json={"email": "alice@enterprise.com", "password": "StrongPassword!1"},
    )
    assert login_ok.status_code == 200
    assert login_ok.json()["access_token"]

    # Login with wrong password -> 401
    login_bad = client.post(
        "/api/auth/login",
        json={"email": "alice@enterprise.com", "password": "wrong-password"},
    )
    assert login_bad.status_code == 401

    # Unauthenticated access to /me -> 401
    assert client.get("/api/auth/me").status_code == 401

    # Authenticated /me & update RAG settings
    headers = {"Authorization": f"Bearer {token}"}
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["organization"] == "Meridian Legal"

    upd = client.patch(
        "/api/auth/settings",
        headers=headers,
        json={"chunk_size": 1000, "chunk_overlap": 200, "top_k": 4, "similarity_threshold": 0.3},
    )
    assert upd.status_code == 200
    updated_user = upd.json()
    assert updated_user["chunk_size"] == 1000
    assert updated_user["chunk_overlap"] == 200
    assert updated_user["top_k"] == 4
    assert updated_user["similarity_threshold"] == 0.3
