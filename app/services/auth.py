import asyncio
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from app.errors import AppError
from app.models import AccessToken
from app.repositories import users


def make_password_hash(password: str, salt: bytes | None = None) -> str:
    if salt is None:
        salt = secrets.token_bytes(16)
    password_hash = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32
    )
    return salt.hex() + ":" + password_hash.hex()


def get_token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class AuthService:
    def __init__(self, sessions):
        self.sessions = sessions

    async def login(self, username: str, password: str) -> str:
        async with self.sessions.begin() as session:
            user = await users.find_by_username(session, username)
            if user is None:
                raise AppError("UNAUTHORIZED", "Неверный логин или пароль")

            salt_text, saved_hash = user.password_hash.split(":", 1)
            candidate = await asyncio.to_thread(
                make_password_hash, password, bytes.fromhex(salt_text)
            )
            if not hmac.compare_digest(candidate.split(":", 1)[1], saved_hash):
                raise AppError("UNAUTHORIZED", "Неверный логин или пароль")

            token = secrets.token_urlsafe(32)
            session.add(
                AccessToken(
                    digest=get_token_hash(token),
                    user_id=user.id,
                    expires_at=datetime.now(UTC) + timedelta(hours=8),
                )
            )
            return token

    async def get_user(self, token: str | None):
        if not token:
            raise AppError("UNAUTHORIZED", "Требуется действующий токен")

        async with self.sessions() as session:
            user = await users.find_by_token(session, get_token_hash(token))
            if user is None:
                raise AppError("UNAUTHORIZED", "Требуется действующий токен")
            return user


def check_admin(user):
    if user.role != "admin":
        raise AppError("FORBIDDEN", "Операция доступна только администратору")
