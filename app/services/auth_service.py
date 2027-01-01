import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import (
    DUMMY_HASH,
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models import RefreshToken, User
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import TokenPair
from app.schemas.user import UserCreate


class AuthService:
    """Business rules for registering, logging in and sessions. Knows nothing about HTTP."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.tokens = RefreshTokenRepository(session)

    async def register(self, data: UserCreate) -> User:
        email = data.email.lower()
        if await self.users.get_by_email(email) is not None:
            raise ConflictError("Email is already registered")

        user = User(
            email=email,
            password_hash=hash_password(data.password),
            full_name=data.full_name,
        )
        self.users.add(user)
        try:
            await self.session.commit()
        except IntegrityError:
            # Two sign-ups with the same email at the same moment: both passed the
            # check above, but the UNIQUE constraint lets only one insert succeed.
            await self.session.rollback()
            raise ConflictError("Email is already registered")
        return user

    async def authenticate(self, email: str, password: str) -> TokenPair:
        user = await self.users.get_by_email(email.lower())
        if user is None:
            verify_password(password, DUMMY_HASH)  # same work, same timing
            raise AuthenticationError("Incorrect email or password")
        if not verify_password(password, user.password_hash) or not user.is_active:
            raise AuthenticationError("Incorrect email or password")
        return await self._issue_tokens(user.id)

    async def refresh(self, raw_token: str) -> TokenPair:
        now = datetime.now(UTC)
        token = await self.tokens.get_by_hash_for_update(hash_refresh_token(raw_token))
        if token is None:
            raise AuthenticationError("Invalid refresh token")

        if token.revoked_at is not None:
            # A token that was already used is being used again. Either the user
            # or an attacker holds a stolen copy, and we can't tell which, so end
            # every session for this user. Everyone has to log in again.
            await self.tokens.revoke_all_for_user(token.user_id, now)
            await self.session.commit()
            raise AuthenticationError("Refresh token has been revoked")

        if token.expires_at <= now:
            raise AuthenticationError("Refresh token has expired")

        user = await self.users.get_by_id(token.user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("Invalid refresh token")

        # Rotation: the old refresh token dies, a new pair is issued.
        token.revoked_at = now
        return await self._issue_tokens(user.id)

    async def logout(self, raw_token: str) -> None:
        token = await self.tokens.get_by_hash_for_update(hash_refresh_token(raw_token))
        if token is not None and token.revoked_at is None:
            token.revoked_at = datetime.now(UTC)
            await self.session.commit()
        # An unknown or already-revoked token is not an error: the result is the same.

    async def _issue_tokens(self, user_id: uuid.UUID) -> TokenPair:
        raw_refresh = generate_refresh_token()
        self.tokens.add(
            RefreshToken(
                user_id=user_id,
                token_hash=hash_refresh_token(raw_refresh),
                expires_at=datetime.now(UTC)
                + timedelta(days=settings.refresh_token_expire_days),
            )
        )
        await self.session.commit()
        return TokenPair(
            access_token=create_access_token(user_id), refresh_token=raw_refresh
        )