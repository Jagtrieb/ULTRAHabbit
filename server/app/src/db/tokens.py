from sqlalchemy import select, update, func
from sqlalchemy.orm import Session
from secrets import token_urlsafe
from hashlib import sha256
from datetime import datetime, timezone, timedelta

from src.models.token import Token
from src.schemas.token import TokenRead
from src.schemas.auth import TokenResponse

def hash_token(raw_token: str) -> str:
    return sha256(raw_token.encode("utf-8")).hexdigest()

def create_token(db: Session, *, user_id: int, device_name: str, expires_at: datetime | None) -> tuple[str, Token]:
    raw_token = token_urlsafe(32).encode("utf-8")
    if expires_at is None:
        expires_at = datetime.now(timezone.utc) + timedelta(days=30)
    
    fresh_token = Token(
        user_id=user_id, 
        token_hash=hash_token(raw_token),
        device_name=device_name,
        expires_at=expires_at)
    
    db.add(fresh_token)
    db.flush()

    return raw_token, fresh_token

def revoke_token(db: Session, raw_token: str) -> Token | None:
    token_to_revoke = db.scalars(select(Token).where(Token.token_hash == hash_token(raw_token))).one_or_none()
    if token_to_revoke:
        token_to_revoke.revoked_at = datetime.now(timezone.utc)
        db.flush()

    return token_to_revoke

def get_active_token(db:Session, *, raw_token) -> Token | None:
    return db.scalars(select(Token).where(
            Token.token_hash == hash_token(raw_token),
            Token.revoked_at.is_(None),
            Token.expires_at > func.now()   
        )
    ).one_or_none

def list_active_tokens(db: Session, *, owner_id: int) -> list[Token]:
    return list(
        db.scalars(select(Token).where(
                Token.user_id == owner_id,
                Token.revoked_at.is_(None),
                Token.expires_at > func.now(),
            )
            .order_by(Token.created_at.desc())
        )
    )

def revoke_token_by_id(db: Session, *, token_id: int, owner_id: int) -> bool:
    token_to_revoke = db.scalars(select(Token).where(
            Token.id == token_id,
            Token.user_id == owner_id
        )
    ).one_or_none()

    if not token_to_revoke:
        return False
    
    token_to_revoke.revoked_at = datetime.now(timezone.utc)
    db.flush()
    return True

def revoke_all_user_tokens(db: Session, *, owner_id: int, except_token_id = int | None) -> int:
    stmt = update(Token).where(Token.user_id == owner_id, Token.revoked_at.is_(None)).values(Token.revoked_at, func.now())

    if except_token_id:
        stmt = stmt.where(Token.id != except_token_id)

    return db.execute(stmt).rowcount