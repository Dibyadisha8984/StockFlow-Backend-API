import os

# Import SQLAlchemy components
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker, DeclarativeBase

# Import environment variable loader
from dotenv import load_dotenv

# Load variables from .env file
load_dotenv()

# Prepare PostgreSQL connection details
DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME", "stockflow_db"),
)

# Create database engine
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)

# Create database session factory
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False
)

# Base class for database models
class Base(DeclarativeBase):
    pass

# Provide a database session to APIs
def get_db():

    # Open database session
    db = SessionLocal()

    try:
        yield db

    finally:
        # Close session after API execution
        db.close()