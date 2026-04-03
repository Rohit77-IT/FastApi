from collections.abc import AsyncGenerator
import uuid

from sqlalchemy import Column, String, Text, DateTime, ForeignKey
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, relationship
from datetime import datetime
from fastapi_users.db import SQLAlchemyUserDatabase, SQLAlchemyBaseUserTableUUID
from fastapi import Depends
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy import text


DATABASE_URL = "sqlite+aiosqlite:///./test.db"

class Base(DeclarativeBase):
    pass

class User(Base, SQLAlchemyBaseUserTableUUID):
    # FastAPI Users' SQLAlchemy table name is "user" (singular) by default.
    # If we don't set this explicitly, SQLAlchemy may generate a different name ("users"),
    # and then Post.user_id ForeignKey won't match, breaking mapper initialization.
    __tablename__ = "user"
    posts = relationship("Post", back_populates="user")


class Post(Base):
    __tablename__ = "posts"

    # SQLite has no native UUID type; store UUIDs as 36-char strings.
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # Store the owning user's id as a string UUID to avoid driver/type issues with SQLite.
    user_id = Column(String(36), ForeignKey("user.id"), nullable=False)
    caption = Column(Text)
    url = Column(String , nullable = False)
    file_type = Column(String , nullable = False)
    file_name = Column(String , nullable = False)
    created_at = Column(DateTime , default = datetime.utcnow)

    user = relationship("User", back_populates="posts")

engine = create_async_engine(
    DATABASE_URL,
    # Helps avoid "SQLite objects created in a thread..." issues in some setups.
    connect_args={"check_same_thread": False},
)
async_session_maker = async_sessionmaker(engine, expire_on_commit=False)

async def create_db_and_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

        # Lightweight SQLite schema migration (no Alembic):
        # Add posts.user_id if it doesn't exist yet.
        # This prevents 500 errors like: "table posts has no column named user_id".
        try:
            result = await conn.execute(text("PRAGMA table_info('posts')"))
            columns = {row[1] for row in result.fetchall()}  # row[1] is column name
            if "user_id" not in columns:
                await conn.execute(text("ALTER TABLE posts ADD COLUMN user_id VARCHAR(36)"))
        except Exception:
            # If anything goes wrong here, ignore it; create_all already succeeded.
            pass

async def get_asynced_session() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_maker() as session:
        yield session

async def get_user_db(session: AsyncSession = Depends(get_asynced_session)):
    yield SQLAlchemyUserDatabase(session, User)
