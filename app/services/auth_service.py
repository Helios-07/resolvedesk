from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import DUMMY_HASH, create_access_token, hash_password, verify_password
from app.models import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreate


class AuthService:
    """Business rules for registering and logging in. Knows nothing about HTTP."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)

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

    async def authenticate(self, email: str, password: str) -> str:
        user = await self.users.get_by_email(email.lower())
        if user is None:
            verify_password(password, DUMMY_HASH)  # same work, same timing
            raise AuthenticationError("Incorrect email or password")
        if not verify_password(password, user.password_hash) or not user.is_active:
            raise AuthenticationError("Incorrect email or password")
        return create_access_token(user.id)