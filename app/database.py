import os
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

load_dotenv()


DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")

DB_URL = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
# Bulutdagi bazalar (masalan Neon) uchun: DB_SSLMODE=require
if os.getenv("DB_SSLMODE"):
    DB_URL += f"?sslmode={os.getenv('DB_SSLMODE')}"

engine = create_engine(DB_URL)

SessionLocal = sessionmaker(autocommit=False, bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


def get_db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


db_dep = Annotated[Session, Depends(get_db)]
