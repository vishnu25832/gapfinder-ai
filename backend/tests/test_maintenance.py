
import hashlib
import runpy
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import database
import seed_demo
from models import Base, Student


@pytest.fixture
def isolated_database(monkeypatch):
    """Provide a temporary SQLite database for maintenance tests."""

    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=test_engine)

    TestingSession = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
    )

    monkeypatch.setattr(seed_demo, "engine", test_engine)
    monkeypatch.setattr(seed_demo, "SessionLocal", TestingSession)

    yield TestingSession

    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


# =========================================================
# PASSWORD HASHING
# =========================================================

def test_hash_password_returns_salt_and_hash():
    result = seed_demo.hash_password("demo123")

    salt, password_hash = result.split("$")

    assert len(salt) == 32
    assert len(password_hash) == 64


def test_hash_password_uses_random_salt():
    first_hash = seed_demo.hash_password("demo123")
    second_hash = seed_demo.hash_password("demo123")

    assert first_hash != second_hash


def test_hash_password_uses_pbkdf2_sha256():
    password = "demo123"

    result = seed_demo.hash_password(password)

    salt, stored_hash = result.split("$")

    expected_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        200000,
    ).hex()

    assert stored_hash == expected_hash


# =========================================================
# DEMO USER SEEDING
# =========================================================

def test_seed_demo_user_creates_account(isolated_database):
    seed_demo.seed_demo_user()

    db = isolated_database()

    try:
        student = db.query(Student).filter_by(
            username="demo"
        ).first()

        assert student is not None
        assert student.username == "demo"

        salt, stored_hash = student.password_hash.split("$")

        expected_hash = hashlib.pbkdf2_hmac(
            "sha256",
            "demo123".encode(),
            salt.encode(),
            200000,
        ).hex()

        assert stored_hash == expected_hash

    finally:
        db.close()


def test_seed_demo_user_does_not_create_duplicate(
    isolated_database,
    capsys,
):
    seed_demo.seed_demo_user()

    first_output = capsys.readouterr()

    db = isolated_database()

    try:
        original_student = db.query(Student).filter_by(
            username="demo"
        ).first()

        original_hash = original_student.password_hash

    finally:
        db.close()

    seed_demo.seed_demo_user()

    second_output = capsys.readouterr()

    db = isolated_database()

    try:
        students = db.query(Student).filter_by(
            username="demo"
        ).all()

        assert len(students) == 1
        assert students[0].password_hash == original_hash

    finally:
        db.close()

    assert "Demo account created successfully!" in first_output.out
    assert "Demo account already exists!" in second_output.out


def test_seed_demo_script_runs_main_entrypoint(
    isolated_database,
    monkeypatch,
    capsys,
):
    monkeypatch.setattr(database, "engine", seed_demo.engine)
    monkeypatch.setattr(
        database,
        "SessionLocal",
        seed_demo.SessionLocal,
    )

    script_path = (
        Path(__file__).resolve().parents[1]
        / "seed_demo.py"
    )

    runpy.run_path(
        str(script_path),
        run_name="__main__",
    )

    captured = capsys.readouterr()

    assert "Demo account created successfully!" in captured.out

    db = isolated_database()

    try:
        student = db.query(Student).filter_by(
            username="demo"
        ).first()

        assert student is not None

    finally:
        db.close()


# =========================================================
# DATABASE INITIALIZATION SCRIPT
# =========================================================

def test_init_database_script_calls_init_db(monkeypatch):
    calls = []

    def fake_init_db():
        calls.append(True)

    monkeypatch.setattr(database, "init_db", fake_init_db)

    script_path = (
        Path(__file__).resolve().parents[1]
        / "init_database.py"
    )

    runpy.run_path(
        str(script_path),
        run_name="__main__",
    )

    assert calls == [True]
