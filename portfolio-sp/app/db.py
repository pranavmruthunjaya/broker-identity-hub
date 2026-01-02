import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

# SQLite is a file-based database.
# This keeps setup simple for learning and works perfectly for local labs.
DB_PATH = os.getenv("PORTFOLIO_DB_PATH", "portfolio_sp.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"

# check_same_thread=False is required for SQLite when used with FastAPI in this style.
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

class Base(DeclarativeBase):
    pass

def get_db():
    """
    FastAPI dependency that provides one DB session per request.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
