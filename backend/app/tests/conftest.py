import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User

PASSWORD = "secret123"


@pytest.fixture()
def db():
    # In-memory SQLite keeps tests fast and independent of your PostgreSQL data.
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False)()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture()
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


def make_user(db, email: str, role: str) -> User:
    user = User(email=email, full_name=email.split("@")[0], hashed_password=hash_password(PASSWORD), role=role)
    db.add(user)
    db.commit()
    return user


@pytest.fixture()
def auth(client, db):
    """Return a function: auth('sales') -> Authorization header for a user with that role."""

    def _auth(role: str) -> dict:
        email = f"{role}@test.com"
        from sqlalchemy import select

        if db.scalar(select(User).where(User.email == email)) is None:
            make_user(db, email, role)
        res = client.post("/api/auth/login", data={"username": email, "password": PASSWORD})
        assert res.status_code == 200, res.text
        return {"Authorization": f"Bearer {res.json()['access_token']}"}

    return _auth
