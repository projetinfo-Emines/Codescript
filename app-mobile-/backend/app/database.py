from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import settings

def create_db_engine():
    try:
        eng = create_engine(
            settings.DATABASE_URL,
            echo=False,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 2}
        )
        with eng.connect() as conn:
            pass
        return eng
    except Exception as e:
        print(f"⚠️ PostgreSQL unavailable ({e}). Falling back to local SQLite.")
        return create_engine(
            "sqlite:///./um6p_attendance.db",
            echo=False,
            connect_args={"check_same_thread": False}
        )

engine = create_db_engine()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
