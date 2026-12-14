import asyncio
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from app.errors import Problem
from app.models import Token, User
from app.repositories import auth


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt if salt is not None else secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)
    return salt.hex() + ":" + digest.hex()


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class AuthService:
    def __init__(self, sessions):
        self.sessions = sessions

    async def issue(self, username: str, password: str) -> str:
        async with self.sessions.begin() as session:
            user = await auth.by_username(session, username)
            if user:
                salt = bytes.fromhex(user.password_hash.split(":")[0])
                candidate = await asyncio.to_thread(hash_password, password, salt)
                if hmac.compare_digest(candidate, user.password_hash):
                    token = secrets.token_urlsafe(32)
                    session.add(Token(
                        digest=token_digest(token),
                        user_id=user.id,
                        expires_at=datetime.now(UTC) + timedelta(hours=8),
                    ))
                    return token
        raise Problem("UNAUTHORIZED", "Неверный логин или пароль")

    async def identify(self, token: str | None) -> User:
        if token:
            async with self.sessions() as session:
                user = await auth.user_with_token(session, token_digest(token))
                if user:
                    return user
        raise Problem("UNAUTHORIZED", "Требуется действующий токен")


def require_admin(user: User):
    if user.role != "admin":
        raise Problem("FORBIDDEN", "Операция доступна только администратору")
