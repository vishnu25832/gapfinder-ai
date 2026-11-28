
import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session as SQLAlchemySession
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import StaticPool

import quiz

from database import Base, get_db
from dependencies import get_current_student
from models import (
    Student,
    Topic,
    QuizSession,
    QuizQuestion,
    QuizAttempt,
    QuizResponse,
)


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
        username="quiz_test_user",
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
    app.include_router(quiz.router)

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_student] = lambda: student

    with TestClient(app) as test_client:
        yield test_client, TestingSession, student

    db.close()
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def create_topic(db, student_id, name="DBMS Fundamentals"):
    topic = Topic(
        student_id=student_id,
        name=name,
    )

    db.add(topic)
    db.commit()
    db.refresh(topic)

    return topic


def create_pending_quiz(db, student_id, topic_id):
    session = QuizSession(
        student_id=student_id,
        topic_id=topic_id,
        difficulty="medium",
        total_questions=2,
        status="pending",
    )

    db.add(session)
    db.flush()

    questions = [
        QuizQuestion(
            session_id=session.id,
            topic_id=topic_id,
            question="What does DBMS stand for?",
            option_a="Database Management System",
            option_b="Data Backup Management Software",
            option_c="Digital Base Management System",
            option_d="Database Monitoring Service",
            correct_answer="A",
            explanation="DBMS stands for Database Management System.",
            difficulty="medium",
        ),
        QuizQuestion(
            session_id=session.id,
            topic_id=topic_id,
            question="What is a primary key?",
            option_a="A duplicate value",
            option_b="A unique identifier",
            option_c="A table name",
            option_d="A database file",
            correct_answer="B",
            explanation="A primary key uniquely identifies a record.",
            difficulty="medium",
        ),
    ]

    db.add_all(questions)
    db.commit()
    db.refresh(session)

    for question in questions:
        db.refresh(question)

    return session, questions


def test_generate_quiz_success(client, monkeypatch):
    test_client, TestingSession, student = client

    db = TestingSession()
    topic = create_topic(db, student.id)

    monkeypatch.setattr(
        quiz,
        "retrieve_context",
        lambda **kwargs: [
            {
                "filename": "dbms_notes.pdf",
                "content": "DBMS study material",
                "page": 1,
                "distance": 0.2,
            }
        ],
    )

    generated_questions = [
        {
            "question": "What does DBMS stand for?",
            "option_a": "Database Management System",
            "option_b": "Data Backup Software",
            "option_c": "Digital Base System",
            "option_d": "Database Monitoring Service",
            "correct_answer": "A",
            "explanation": "DBMS stands for Database Management System.",
            "difficulty": "medium",
        }
    ]

    monkeypatch.setattr(
        quiz,
        "generate_quiz_questions",
        lambda **kwargs: {"questions": generated_questions},
    )

    response = test_client.post(
        "/quiz/generate",
        json={
            "topic_id": topic.id,
            "count": 1,
            "difficulty": "medium",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Diagnostic quiz generated successfully"
    assert data["topic"] == "DBMS Fundamentals"
    assert data["difficulty"] == "medium"
    assert data["total_questions"] == 1

    # Correct answers and explanations must not be exposed.
    question = data["questions"][0]

    assert "correct_answer" not in question
    assert "explanation" not in question
    assert set(question["options"].keys()) == {"A", "B", "C", "D"}

    db.close()


def test_generate_quiz_rejects_invalid_difficulty(client):
    test_client, TestingSession, student = client

    db = TestingSession()
    topic = create_topic(db, student.id)
    db.close()

    response = test_client.post(
        "/quiz/generate",
        json={
            "topic_id": topic.id,
            "count": 5,
            "difficulty": "extreme",
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Difficulty must be easy, medium, or hard"
    )


def test_generate_quiz_rejects_unknown_topic(client):
    test_client, _, _ = client

    response = test_client.post(
        "/quiz/generate",
        json={
            "topic_id": 999,
            "count": 5,
            "difficulty": "medium",
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Topic not found"


def test_generate_quiz_without_study_material(client, monkeypatch):
    test_client, TestingSession, student = client

    db = TestingSession()
    topic = create_topic(db, student.id)
    db.close()

    monkeypatch.setattr(
        quiz,
        "retrieve_context",
        lambda **kwargs: [],
    )

    response = test_client.post(
        "/quiz/generate",
        json={
            "topic_id": topic.id,
            "count": 5,
            "difficulty": "medium",
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "No relevant study notes or past papers found"
    )


def test_submit_quiz_success(client):
    test_client, TestingSession, student = client

    db = TestingSession()
    topic = create_topic(db, student.id)
    session, questions = create_pending_quiz(
        db,
        student.id,
        topic.id,
    )

    session_id = session.id
    question_ids = [question.id for question in questions]
    db.close()

    response = test_client.post(
        "/quiz/submit",
        json={
            "session_id": session_id,
            "answers": [
                {
                    "question_id": question_ids[0],
                    "selected_answer": "A",
                },
                {
                    "question_id": question_ids[1],
                    "selected_answer": "C",
                },
            ],
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Quiz submitted successfully"
    assert data["total_questions"] == 2
    assert data["correct_answers"] == 1
    assert data["incorrect_answers"] == 1
    assert data["accuracy"] == 50.0
    assert len(data["review"]) == 2

    assert data["review"][0]["is_correct"] is True
    assert data["review"][1]["is_correct"] is False
    assert data["review"][1]["correct_answer"] == "B"

    db = TestingSession()

    saved_attempt = db.query(QuizAttempt).filter(
        QuizAttempt.student_id == student.id
    ).first()

    saved_session = db.query(QuizSession).filter(
        QuizSession.id == session_id
    ).first()

    saved_responses = db.query(QuizResponse).filter(
        QuizResponse.attempt_id == saved_attempt.id
    ).all()

    assert saved_attempt.accuracy == 50.0
    assert saved_attempt.correct_answers == 1
    assert saved_session.status == "completed"
    assert len(saved_responses) == 2

    db.close()


def test_submit_quiz_rejects_missing_answers(client):
    test_client, TestingSession, student = client

    db = TestingSession()
    topic = create_topic(db, student.id)
    session, questions = create_pending_quiz(
        db,
        student.id,
        topic.id,
    )

    session_id = session.id
    question_id = questions[0].id
    db.close()

    response = test_client.post(
        "/quiz/submit",
        json={
            "session_id": session_id,
            "answers": [
                {
                    "question_id": question_id,
                    "selected_answer": "A",
                }
            ],
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Submit an answer for every question"
    )


def test_submit_quiz_rejects_duplicate_question_ids(client):
    test_client, TestingSession, student = client

    db = TestingSession()
    topic = create_topic(db, student.id)
    session, questions = create_pending_quiz(
        db,
        student.id,
        topic.id,
    )

    session_id = session.id
    question_id = questions[0].id
    db.close()

    response = test_client.post(
        "/quiz/submit",
        json={
            "session_id": session_id,
            "answers": [
                {
                    "question_id": question_id,
                    "selected_answer": "A",
                },
                {
                    "question_id": question_id,
                    "selected_answer": "B",
                },
            ],
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Duplicate question IDs are not allowed"
    )


def test_submit_quiz_rejects_invalid_answer(client):
    test_client, TestingSession, student = client

    db = TestingSession()
    topic = create_topic(db, student.id)
    session, questions = create_pending_quiz(
        db,
        student.id,
        topic.id,
    )

    session_id = session.id
    question_ids = [question.id for question in questions]
    db.close()

    response = test_client.post(
        "/quiz/submit",
        json={
            "session_id": session_id,
            "answers": [
                {
                    "question_id": question_ids[0],
                    "selected_answer": "X",
                },
                {
                    "question_id": question_ids[1],
                    "selected_answer": "B",
                },
            ],
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Answers must be A, B, C, or D"
    )


def test_submit_quiz_rejects_already_completed_session(client):
    test_client, TestingSession, student = client

    db = TestingSession()
    topic = create_topic(db, student.id)
    session, _ = create_pending_quiz(
        db,
        student.id,
        topic.id,
    )

    session.status = "completed"
    session_id = session.id
    db.commit()
    db.close()

    response = test_client.post(
        "/quiz/submit",
        json={
            "session_id": session_id,
            "answers": [],
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "This quiz has already been submitted"
    )


def test_get_quiz_history(client):
    test_client, TestingSession, student = client

    db = TestingSession()
    topic = create_topic(db, student.id)

    attempt = QuizAttempt(
        student_id=student.id,
        topic_id=topic.id,
        total_questions=10,
        correct_answers=8,
        accuracy=80.0,
    )

    db.add(attempt)
    db.commit()
    db.close()

    response = test_client.get("/quiz/history")

    assert response.status_code == 200

    data = response.json()

    assert data["student_id"] == student.id
    assert data["total_attempts"] == 1
    assert len(data["history"]) == 1

    history = data["history"][0]

    assert history["topic_name"] == "DBMS Fundamentals"
    assert history["total_questions"] == 10
    assert history["correct_answers"] == 8
    assert history["accuracy"] == 80.0


def test_get_diagnostic_analysis(client, monkeypatch):
    test_client, _, student = client

    expected_analysis = {
        "student_id": student.id,
        "total_attempts": 1,
        "overall_accuracy": 80.0,
        "proficiency": "Proficient",
    }

    def mock_analysis(db, student_id):
        assert student_id == student.id
        return expected_analysis

    monkeypatch.setattr(
        quiz,
        "analyze_student_performance",
        mock_analysis,
    )

    response = test_client.get("/quiz/analysis")

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == (
        "Diagnostic analysis generated successfully"
    )
    assert data["analysis"] == expected_analysis

# =========================================================
# ERROR-HANDLING AND EDGE-CASE TESTS
# =========================================================

def test_generate_quiz_handles_unexpected_error(client, monkeypatch):
    test_client, TestingSession, student = client

    db = TestingSession()
    topic = create_topic(db, student.id)
    db.close()

    monkeypatch.setattr(
        quiz,
        "retrieve_context",
        lambda **kwargs: [{"content": "DBMS study material"}],
    )

    def raise_error(**kwargs):
        raise RuntimeError("Gemini API failure")

    monkeypatch.setattr(quiz, "generate_quiz_questions", raise_error)

    response = test_client.post(
        "/quiz/generate",
        json={
            "topic_id": topic.id,
            "count": 5,
            "difficulty": "medium",
        },
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Quiz generation failed: Gemini API failure"
    )


def test_submit_quiz_rejects_unknown_session(client):
    test_client, _, _ = client

    response = test_client.post(
        "/quiz/submit",
        json={"session_id": 999, "answers": []},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Quiz session not found"


def test_submit_quiz_rejects_question_ids_not_in_session(client):
    test_client, TestingSession, student = client

    db = TestingSession()
    topic = create_topic(db, student.id)
    session, _ = create_pending_quiz(db, student.id, topic.id)
    session_id = session.id
    db.close()

    response = test_client.post(
        "/quiz/submit",
        json={
            "session_id": session_id,
            "answers": [
                {"question_id": 999, "selected_answer": "A"},
                {"question_id": 1000, "selected_answer": "B"},
            ],
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Submitted questions do not match this quiz session"
    )


def test_submit_quiz_handles_integrity_error(client, monkeypatch):
    test_client, TestingSession, student = client

    db = TestingSession()
    topic = create_topic(db, student.id)
    session, questions = create_pending_quiz(db, student.id, topic.id)
    session_id = session.id
    question_ids = [question.id for question in questions]
    db.close()

    def raise_integrity_error(self):
        raise IntegrityError(
            "INSERT", {}, Exception("Database constraint failure")
        )

    monkeypatch.setattr(SQLAlchemySession, "commit", raise_integrity_error)

    response = test_client.post(
        "/quiz/submit",
        json={
            "session_id": session_id,
            "answers": [
                {"question_id": question_ids[0], "selected_answer": "A"},
                {"question_id": question_ids[1], "selected_answer": "B"},
            ],
        },
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Failed to save quiz results"


def test_submit_quiz_handles_unexpected_error(client, monkeypatch):
    test_client, TestingSession, student = client

    db = TestingSession()
    topic = create_topic(db, student.id)
    session, questions = create_pending_quiz(db, student.id, topic.id)
    session_id = session.id
    question_ids = [question.id for question in questions]
    db.close()

    def raise_error(*args, **kwargs):
        raise RuntimeError("Unexpected database failure")

    monkeypatch.setattr(quiz, "QuizAttempt", raise_error)

    response = test_client.post(
        "/quiz/submit",
        json={
            "session_id": session_id,
            "answers": [
                {"question_id": question_ids[0], "selected_answer": "A"},
                {"question_id": question_ids[1], "selected_answer": "B"},
            ],
        },
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Quiz submission failed: Unexpected database failure"
    )


def test_get_diagnostic_analysis_handles_error(client, monkeypatch):
    test_client, _, _ = client

    def raise_error(db, student_id):
        raise RuntimeError("Analysis calculation failed")

    monkeypatch.setattr(quiz, "analyze_student_performance", raise_error)

    response = test_client.get("/quiz/analysis")

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Diagnostic analysis failed: Analysis calculation failed"
    )

