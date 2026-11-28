
import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import topics

from database import Base, get_db
from dependencies import get_current_student
from models import Student, Topic, TopicSource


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

    db = TestingSession()

    student = Student(
        username="topic_test_user",
        password_hash="test_hash",
    )

    db.add(student)
    db.commit()
    db.refresh(student)

    def override_get_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app = FastAPI()
    app.include_router(topics.router)

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_student] = lambda: student

    with TestClient(app) as test_client:
        yield test_client, TestingSession, student

    db.close()
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_get_topics_when_none_exist(client):
    test_client, _, student = client

    response = test_client.get("/topics/")

    assert response.status_code == 200

    data = response.json()

    assert data["student_id"] == student.id
    assert data["total_topics"] == 0
    assert data["topics"] == []


def test_get_topics_with_source_references(client):
    test_client, TestingSession, student = client

    db = TestingSession()

    topic = Topic(
        student_id=student.id,
        name="Database Fundamentals",
        parent_topic="DBMS",
        exam_frequency=5,
    )

    db.add(topic)
    db.flush()

    source = TopicSource(
        topic_id=topic.id,
        filename="dbms_notes.pdf",
        page=3,
        chunk_index=2,
    )

    db.add(source)
    db.commit()

    topic_id = topic.id
    db.close()

    response = test_client.get("/topics/")

    assert response.status_code == 200

    data = response.json()

    assert data["total_topics"] == 1

    topic_result = data["topics"][0]

    assert topic_result["id"] == topic_id
    assert topic_result["name"] == "Database Fundamentals"
    assert topic_result["parent_topic"] == "DBMS"
    assert topic_result["exam_frequency"] == 5

    assert topic_result["sources"] == [
        {
            "filename": "dbms_notes.pdf",
            "page": 3,
            "chunk_index": 2,
        }
    ]


def test_topics_are_isolated_by_student(client):
    test_client, TestingSession, student = client

    db = TestingSession()

    other_student = Student(
        username="another_student",
        password_hash="test_hash",
    )

    db.add(other_student)
    db.flush()

    db.add(
        Topic(
            student_id=other_student.id,
            name="Other Student Topic",
        )
    )

    db.add(
        Topic(
            student_id=student.id,
            name="My DBMS Topic",
        )
    )

    db.commit()
    db.close()

    response = test_client.get("/topics/")

    assert response.status_code == 200

    data = response.json()

    assert data["total_topics"] == 1
    assert data["topics"][0]["name"] == "My DBMS Topic"


def test_generate_topics_success(client, monkeypatch):
    test_client, _, student = client

    expected_topic_map = [
        {
            "name": "Database Fundamentals",
            "parent_topic": None,
        }
    ]

    def mock_generate_topic_map(student_id, db):
        assert student_id == student.id
        return expected_topic_map

    monkeypatch.setattr(
        topics,
        "generate_and_save_topic_map",
        mock_generate_topic_map,
    )

    response = test_client.post("/topics/generate")

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Topic map generated successfully"
    assert data["student_id"] == student.id
    assert data["topic_map"] == expected_topic_map


def test_generate_topics_without_syllabus(client, monkeypatch):
    test_client, _, _ = client

    def mock_generate_topic_map(student_id, db):
        raise ValueError("No syllabus content found")

    monkeypatch.setattr(
        topics,
        "generate_and_save_topic_map",
        mock_generate_topic_map,
    )

    response = test_client.post("/topics/generate")

    assert response.status_code == 400
    assert response.json()["detail"] == "No syllabus content found"


def test_generate_topics_handles_internal_error(client, monkeypatch):
    test_client, _, _ = client

    def mock_generate_topic_map(student_id, db):
        raise RuntimeError("Test generation failure")

    monkeypatch.setattr(
        topics,
        "generate_and_save_topic_map",
        mock_generate_topic_map,
    )

    response = test_client.post("/topics/generate")

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Topic generation failed: Test generation failure"
    )
