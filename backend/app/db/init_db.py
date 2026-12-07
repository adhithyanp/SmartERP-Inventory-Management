"""Quick-start helper: create all tables directly (without Alembic).

Prefer Alembic migrations for real work:
    alembic revision --autogenerate -m "initial"
    alembic upgrade head
"""
import app.models  # noqa: F401  (registers all models)
from app.db.base import Base
from app.db.session import engine


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


if __name__ == "__main__":
    init_db()
    print("Tables created.")
