from sqlalchemy import func, select

from app.models import AccessToken, User


async def find_by_username(session, username: str):
    return await session.scalar(select(User).where(User.username == username))


async def find_by_token(session, token_hash: str):
    query = (
        select(User)
        .join(AccessToken, AccessToken.user_id == User.id)
        .where(AccessToken.digest == token_hash, AccessToken.expires_at > func.now())
    )
    return await session.scalar(query)
