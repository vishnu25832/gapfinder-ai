
import hashlib

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from models import Student, UserSession
from auth import router as auth_router


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    TestingSession = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app = FastAPI()
    app.include_router(auth_router)
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client, TestingSession

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def create_password_hash(password):
    salt = "test_salt"

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        200000,
    ).hex()

    return f"{salt}${password_hash}"


def create_test_student(TestingSession, password_hash=None):
    db = TestingSession()

    student = Student(
        username="test_user",
        password_hash=(
            password_hash
            if password_hash is not None
            else create_password_hash("test123")
        ),
    )

    db.add(student)
    db.commit()
    db.refresh(student)

    student_id = student.id
    db.close()

    return student_id


def test_successful_login(client):
    test_client, TestingSession = client

    student_id = create_test_student(TestingSession)

    response = test_client.post(
        "/auth/login",
        json={
            "username": "test_user",
            "password": "test123",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Login successful"
    assert data["student_id"] == student_id
    assert data["username"] == "test_user"
    assert data["token_type"] == "bearer"
    assert len(data["access_token"]) > 20

    db = TestingSession()

    stored_session = db.query(UserSession).filter(
        UserSession.student_id == student_id
    ).first()

    assert stored_session is not None
    assert stored_session.token == data["access_token"]

    db.close()


def test_login_with_wrong_password(client):
    test_client, TestingSession = client

    create_test_student(TestingSession)

    response = test_client.post(
        "/auth/login",
        json={
            "username": "test_user",
            "password": "wrong_password",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Invalid username or password"
    )


def test_login_with_unknown_username(client):
    test_client, _ = client

    response = test_client.post(
        "/auth/login",
        json={
            "username": "unknown_user",
            "password": "test123",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Invalid username or password"
    )


def test_login_with_malformed_password_hash(client):
    test_client, TestingSession = client

    create_test_student(
        TestingSession,
        password_hash="invalid_hash",
    )

    response = test_client.post(
        "/auth/login",
        json={
            "username": "test_user",
            "password": "test123",
        },
    )

    assert response.status_code == 401
