import uuid
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash
import hashlib
import secrets

from app.core.config import settings
from app.core.exceptions import AuthenticationError

# Argon2: deliberately slow and memory-hungry, so stolen hashes are expensive to crack.
_password_hash = PasswordHash.recommended()

# Used when the email doesn't exist, so a failed login takes the same time
# whether or not the account exists (prevents discovering emails by timing).
DUMMY_HASH = _password_hash.hash("dummy-password-for-timing")


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return _password_hash.verify(password, hashed)


def create_access_token(user_id: uuid.UUID) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),  # subject: who this token is about
        "type": "access",
        "iat": now,  # issued at
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> uuid.UUID:
    try:
        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
    except jwt.ExpiredSignatureError:
        raise AuthenticationError("Token has expired")
    except jwt.InvalidTokenError:
        raise AuthenticationError("Invalid token")

    if payload.get("type") != "access":
        raise AuthenticationError("Invalid token")
    return uuid.UUID(payload["sub"])

def generate_refresh_token() -> str:
    """A long random string. Opaque: it means nothing by itself, unlike a JWT."""
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    """SHA-256 is enough here: the token is random, so it can't be guessed
    like a password. A fast hash also keeps every refresh request quick."""
    return hashlib.sha256(token.encode()).hexdigest()