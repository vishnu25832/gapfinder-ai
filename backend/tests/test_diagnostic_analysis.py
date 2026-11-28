
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base
from models import (
    Student,
    Topic,
    QuizSession,
    QuizQuestion,
    QuizAttempt,
    QuizResponse,
)
import diagnostic_engine


@pytest.fixture
def db():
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

    session = TestingSession()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def create_analysis_data(db, accuracies, username="test_student"):
    """Create a student, topic and quiz attempts for analysis tests."""

    student = Student(
        username=username,
        password_hash="test_hash",
    )

    db.add(student)
    db.flush()

    topic = Topic(
        student_id=student.id,
        name="DBMS Fundamentals",
    )

    db.add(topic)
    db.flush()

    for index, accuracy in enumerate(accuracies):
        attempt = QuizAttempt(
            student_id=student.id,
            topic_id=topic.id,
            total_questions=100,
            correct_answers=accuracy,
            accuracy=accuracy,
            attempted_at=(
                datetime.now(timezone.utc)
                - timedelta(days=len(accuracies) - index)
            ),
        )

        db.add(attempt)

    db.commit()

    return student, topic


def test_analysis_without_attempts(db):
    student = Student(
        username="test_student",
        password_hash="test_hash",
    )

    db.add(student)
    db.commit()

    result = diagnostic_engine.analyze_student_performance(
        db,
        student.id,
    )

    assert result["total_attempts"] == 0
    assert result["total_questions"] == 0
    assert result["correct_answers"] == 0
    assert result["overall_accuracy"] == 0
    assert result["proficiency"] == "Not Assessed"
    assert result["topic_performance"] == []
    assert result["weak_topics"] == []
    assert result["recommendations"] == []
    assert result["progress"]["trend"] == "No data"


def test_analysis_with_quiz_attempts(db, monkeypatch):
    monkeypatch.setattr(
        diagnostic_engine,
        "retrieve_context",
        lambda **kwargs: [],
    )

    student = Student(
        username="analysis_student",
        password_hash="test_hash",
    )

    db.add(student)
    db.flush()

    topic = Topic(
        student_id=student.id,
        name="DBMS Fundamentals",
    )

    db.add(topic)
    db.flush()

    session_one = QuizSession(
        student_id=student.id,
        topic_id=topic.id,
        difficulty="easy",
        total_questions=2,
    )

    session_two = QuizSession(
        student_id=student.id,
        topic_id=topic.id,
        difficulty="medium",
        total_questions=2,
    )

    db.add_all([session_one, session_two])
    db.flush()

    attempt_one = QuizAttempt(
        student_id=student.id,
        topic_id=topic.id,
        total_questions=2,
        correct_answers=0,
        accuracy=0,
        attempted_at=datetime.now(timezone.utc) - timedelta(days=1),
    )

    attempt_two = QuizAttempt(
        student_id=student.id,
        topic_id=topic.id,
        total_questions=2,
        correct_answers=1,
        accuracy=50,
        attempted_at=datetime.now(timezone.utc),
    )

    db.add_all([attempt_one, attempt_two])
    db.flush()

    questions = [
        QuizQuestion(
            session_id=session_one.id,
            topic_id=topic.id,
            question="What is a DBMS?",
            option_a="Software",
            option_b="Hardware",
            option_c="Network",
            option_d="Compiler",
            correct_answer="A",
            explanation="A DBMS manages databases.",
            difficulty="easy",
        ),
        QuizQuestion(
            session_id=session_one.id,
            topic_id=topic.id,
            question="What is normalization?",
            option_a="Sorting",
            option_b="Organizing data",
            option_c="Deleting data",
            option_d="Encryption",
            correct_answer="B",
            explanation="Normalization organizes database tables.",
            difficulty="easy",
        ),
        QuizQuestion(
            session_id=session_two.id,
            topic_id=topic.id,
            question="What is a primary key?",
            option_a="A duplicate value",
            option_b="A unique identifier",
            option_c="A table name",
            option_d="A database file",
            correct_answer="B",
            explanation="A primary key uniquely identifies a row.",
            difficulty="medium",
        ),
        QuizQuestion(
            session_id=session_two.id,
            topic_id=topic.id,
            question="What is a foreign key?",
            option_a="A relationship constraint",
            option_b="A duplicate table",
            option_c="A query",
            option_d="A database user",
            correct_answer="A",
            explanation="A foreign key references another table.",
            difficulty="medium",
        ),
    ]

    db.add_all(questions)
    db.flush()

    responses = [
        QuizResponse(
            attempt_id=attempt_one.id,
            question_id=questions[0].id,
            selected_answer="B",
            is_correct=0,
        ),
        QuizResponse(
            attempt_id=attempt_one.id,
            question_id=questions[1].id,
            selected_answer="A",
            is_correct=0,
        ),
        QuizResponse(
            attempt_id=attempt_two.id,
            question_id=questions[2].id,
            selected_answer="B",
            is_correct=1,
        ),
        QuizResponse(
            attempt_id=attempt_two.id,
            question_id=questions[3].id,
            selected_answer="B",
            is_correct=0,
        ),
    ]

    db.add_all(responses)
    db.commit()

    result = diagnostic_engine.analyze_student_performance(
        db,
        student.id,
    )

    assert result["total_attempts"] == 2
    assert result["total_questions"] == 4
    assert result["correct_answers"] == 1
    assert result["overall_accuracy"] == 25.0
    assert result["proficiency"] == "Beginner"

    assert len(result["topic_performance"]) == 1

    topic_result = result["topic_performance"][0]

    assert topic_result["topic_name"] == "DBMS Fundamentals"
    assert topic_result["accuracy"] == 25.0
    assert topic_result["proficiency"] == "Beginner"

    assert len(result["weak_topics"]) == 1

    recommendation = result["recommendations"][0]

    assert recommendation["priority"] == "high"
    assert recommendation["recommended_difficulty"] == "easy"
    assert recommendation["study_materials"] == []

    assert result["difficulty_analysis"]["easy"]["total_questions"] == 2
    assert result["difficulty_analysis"]["easy"]["correct_answers"] == 0
    assert result["difficulty_analysis"]["medium"]["total_questions"] == 2
    assert result["difficulty_analysis"]["medium"]["correct_answers"] == 1

    assert result["progress"]["trend"] == "Improving"
    assert result["progress"]["change"] == 50.0


def test_topic_without_attempts_is_skipped(db, monkeypatch):
    monkeypatch.setattr(
        diagnostic_engine,
        "retrieve_context",
        lambda **kwargs: [],
    )

    student, topic = create_analysis_data(
        db,
        [60],
        username="topic_attempt_student",
    )

    unused_topic = Topic(
        student_id=student.id,
        name="Unused Topic",
    )

    db.add(unused_topic)
    db.commit()

    result = diagnostic_engine.analyze_student_performance(
        db,
        student.id,
    )

    topic_names = [
        item["topic_name"]
        for item in result["topic_performance"]
    ]

    assert topic.name in topic_names
    assert "Unused Topic" not in topic_names


@pytest.mark.parametrize(
    "accuracy, expected_priority, expected_difficulty",
    [
        (50, "medium", "medium"),
        (75, "low", "medium"),
        (90, "low", "hard"),
    ],
)
def test_recommendation_accuracy_levels(
    db,
    monkeypatch,
    accuracy,
    expected_priority,
    expected_difficulty,
):
    monkeypatch.setattr(
        diagnostic_engine,
        "retrieve_context",
        lambda **kwargs: [],
    )

    student, _ = create_analysis_data(
        db,
        [accuracy],
        username=f"recommendation_{accuracy}",
    )

    result = diagnostic_engine.analyze_student_performance(
        db,
        student.id,
    )

    recommendation = result["recommendations"][0]

    assert recommendation["accuracy"] == accuracy
    assert recommendation["priority"] == expected_priority
    assert recommendation["recommended_difficulty"] == expected_difficulty


def test_recommendation_includes_retrieved_study_materials(
    db,
    monkeypatch,
):
    expected_materials = [
        {
            "filename": "dbms_notes.pdf",
            "page": 3,
            "content": "Database normalization concepts.",
            "distance": 0.25,
        }
    ]

    monkeypatch.setattr(
        diagnostic_engine,
        "retrieve_context",
        lambda **kwargs: expected_materials,
    )

    student, _ = create_analysis_data(
        db,
        [75],
        username="materials_student",
    )

    result = diagnostic_engine.analyze_student_performance(
        db,
        student.id,
    )

    assert (
        result["recommendations"][0]["study_materials"]
        == expected_materials
    )


def test_retrieval_exception_returns_empty_study_materials(
    db,
    monkeypatch,
):
    def failing_retrieval(**kwargs):
        raise RuntimeError("Vector database unavailable")

    monkeypatch.setattr(
        diagnostic_engine,
        "retrieve_context",
        failing_retrieval,
    )

    student, _ = create_analysis_data(
        db,
        [50],
        username="retrieval_error_student",
    )

    result = diagnostic_engine.analyze_student_performance(
        db,
        student.id,
    )

    assert result["recommendations"][0]["study_materials"] == []


@pytest.mark.parametrize(
    "accuracies, expected_topic_trend, expected_overall_trend, expected_change, expected_proficiency",
    [
        ([60], "Insufficient data", "Insufficient data", 0, "Developing (Provisional)"),
        ([80, 60], "Declining", "Declining", -20.0, "Proficient"),
        ([70, 70], "Stable", "Stable", 0.0, "Proficient"),
    ],
)
def test_topic_and_overall_progress_branches(
    db,
    monkeypatch,
    accuracies,
    expected_topic_trend,
    expected_overall_trend,
    expected_change,
    expected_proficiency,
):
    monkeypatch.setattr(
        diagnostic_engine,
        "retrieve_context",
        lambda **kwargs: [],
    )

    student, _ = create_analysis_data(
        db,
        accuracies,
        username=f"progress_{len(accuracies)}_{accuracies[-1]}",
    )

    result = diagnostic_engine.analyze_student_performance(
        db,
        student.id,
    )

    topic_progress = result["progress"]["topic_progress"][0]

    assert topic_progress["trend"] == expected_topic_trend
    assert result["progress"]["trend"] == expected_overall_trend
    assert result["progress"]["change"] == expected_change
    assert result["proficiency"] == expected_proficiency
