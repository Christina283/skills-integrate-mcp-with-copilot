"""Authentication helpers for the Mergington High School API."""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

PASSWORD_ITERATIONS = 310_000
VALID_ROLES = {"student", "faculty", "administrator"}
bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class User:
    username: str
    password_hash: str
    role: str


def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("Passwords must be at least 12 characters long.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return "$".join(
        (
            "pbkdf2_sha256",
            str(PASSWORD_ITERATIONS),
            base64.urlsafe_b64encode(salt).decode("ascii"),
            base64.urlsafe_b64encode(digest).decode("ascii"),
        )
    )


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algorithm, rounds, salt, expected = password_hash.split("$")
        iterations = int(rounds)
        if algorithm != "pbkdf2_sha256" or not 100_000 <= iterations <= 2_000_000:
            return False
        salt_bytes = base64.urlsafe_b64decode(salt.encode("ascii"))
        expected_bytes = base64.urlsafe_b64decode(expected.encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt_bytes, iterations
    )
    return hmac.compare_digest(actual, expected_bytes)


def is_valid_password_hash(password_hash: str) -> bool:
    try:
        algorithm, rounds, salt, digest = password_hash.split("$")
        iterations = int(rounds)
        salt_bytes = base64.urlsafe_b64decode(salt.encode("ascii"))
        digest_bytes = base64.urlsafe_b64decode(digest.encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        return False
    return (
        algorithm == "pbkdf2_sha256"
        and 100_000 <= iterations <= 2_000_000
        and len(salt_bytes) >= 16
        and len(digest_bytes) == 32
    )


def configured_users() -> dict[str, User]:
    raw_users = os.getenv("SCHOOL_USERS_JSON")
    if not raw_users:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured.",
        )

    try:
        entries = json.loads(raw_users)
        if not isinstance(entries, list):
            raise ValueError("Expected a JSON array")
        users: dict[str, User] = {}
        for entry in entries:
            username = entry["username"]
            password_hash = entry["password_hash"]
            role = entry["role"]
            if (
                not isinstance(username, str)
                or not username
                or not isinstance(password_hash, str)
                or not is_valid_password_hash(password_hash)
                or role not in VALID_ROLES
                or username in users
            ):
                raise ValueError("Invalid user record")
            users[username] = User(username, password_hash, role)
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication user configuration is invalid.",
        ) from error

    return users


def _jwt_secret() -> str:
    secret = os.getenv("JWT_SECRET_KEY", "")
    if len(secret.encode("utf-8")) < 32:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication signing key is not configured.",
        )
    return secret


def authenticate_user(username: str, password: str) -> User | None:
    user = configured_users().get(username)
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user


def create_access_token(user: User) -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "sub": user.username,
            "role": user.role,
            "iat": now,
            "exp": now + 60 * 60,
        },
        _jwt_secret(),
        algorithm="HS256",
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        claims = jwt.decode(
            credentials.credentials,
            _jwt_secret(),
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "role"]},
        )
        username = claims["sub"]
        role = claims["role"]
        user = configured_users().get(username)
        if user is None or user.role != role:
            raise jwt.InvalidTokenError("Unknown or changed user")
    except (jwt.InvalidTokenError, KeyError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None

    return user


def require_roles(*roles: str):
    def role_dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return user

    return role_dependency


if __name__ == "__main__":
    import getpass

    print(hash_password(getpass.getpass("Password to hash: ")))
