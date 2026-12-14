from sqlalchemy import func, select

from app.models import Token, User


async def by_username(session, username):
    return await session.scalar(select(User).where(User.username == username))


async def user_with_token(session, digest):
    query = select(User).join(Token).where(Token.digest == digest, Token.expires_at > func.now())
    return await session.scalar(query)
