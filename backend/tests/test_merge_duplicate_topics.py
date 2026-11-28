
import runpy
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base
from models import (
    Student,
    Topic,
    TopicSource,
    QuizAttempt,
)
import merge_duplicate_topics


@pytest.fixture
def db_session():
    """Create an isolated in-memory SQLite database."""

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()

    db.add_all([
        Student(
            id=1,
            username="student1",
            password_hash="test_hash_1",
        ),
        Student(
            id=2,
            username="student2",
            password_hash="test_hash_2",
        ),
    ])

    db.commit()

    yield db

    db.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def create_topics(db):
    """Create one original topic and one duplicate topic."""

    original = Topic(
        id=22,
        student_id=1,
        name="DBMS Fundamentals",
    )

    duplicate = Topic(
        id=51,
        student_id=1,
        name="DBMS Basics",
    )

    db.add_all([original, duplicate])
    db.commit()

    return original, duplicate


# =========================================================
# SUCCESSFUL MERGE
# =========================================================

def test_successful_merge_moves_quiz_attempts_and_sources(
    db_session,
):
    db = db_session
    create_topics(db)

    db.add(
        QuizAttempt(
            student_id=1,
            topic_id=51,
            total_questions=10,
            correct_answers=8,
            accuracy=80.0,
        )
    )

    db.add_all([
        TopicSource(
            topic_id=22,
            filename="dbms.pdf",
            page=1,
            chunk_index=0,
        ),
        TopicSource(
            topic_id=51,
            filename="dbms.pdf",
            page=1,
            chunk_index=0,
        ),
        TopicSource(
            topic_id=51,
            filename="dbms.pdf",
            page=2,
            chunk_index=0,
        ),
    ])

    db.commit()

    result = merge_duplicate_topics.merge_duplicate_topics(
        db,
        merge_map={51: 22},
        student_id=1,
    )

    attempt = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.student_id == 1)
        .first()
    )

    sources = (
        db.query(TopicSource)
        .filter(TopicSource.topic_id == 22)
        .all()
    )

    remaining_duplicate = (
        db.query(Topic)
        .filter(Topic.id == 51)
        .first()
    )

    assert result["merged_topics"] == 1
    assert result["remaining_topics"] == 1
    assert attempt.topic_id == 22
    assert len(sources) == 2
    assert remaining_duplicate is None

    assert {
        (source.filename, source.page, source.chunk_index)
        for source in sources
    } == {
        ("dbms.pdf", 1, 0),
        ("dbms.pdf", 2, 0),
    }


# =========================================================
# DUPLICATE CITATION HANDLING
# =========================================================

def test_merge_does_not_duplicate_existing_sources(
    db_session,
):
    db = db_session
    create_topics(db)

    db.add_all([
        TopicSource(
            topic_id=22,
            filename="dbms.pdf",
            page=1,
            chunk_index=0,
        ),
        TopicSource(
            topic_id=51,
            filename="dbms.pdf",
            page=1,
            chunk_index=0,
        ),
    ])

    db.commit()

    merge_duplicate_topics.merge_duplicate_topics(
        db,
        merge_map={51: 22},
        student_id=1,
    )

    sources = (
        db.query(TopicSource)
        .filter(TopicSource.topic_id == 22)
        .all()
    )

    assert len(sources) == 1

    assert (
        sources[0].filename,
        sources[0].page,
        sources[0].chunk_index,
    ) == ("dbms.pdf", 1, 0)


# =========================================================
# EMPTY SOURCES AND ATTEMPTS
# =========================================================

def test_merge_works_without_sources_or_quiz_attempts(
    db_session,
):
    db = db_session
    create_topics(db)

    result = merge_duplicate_topics.merge_duplicate_topics(
        db,
        merge_map={51: 22},
        student_id=1,
    )

    assert result["merged_topics"] == 1
    assert result["remaining_topics"] == 1

    assert (
        db.query(QuizAttempt)
        .filter(QuizAttempt.topic_id == 22)
        .count()
        == 0
    )

    assert (
        db.query(TopicSource)
        .filter(TopicSource.topic_id == 22)
        .count()
        == 0
    )


# =========================================================
# VALIDATION
# =========================================================

def test_merge_fails_when_topic_is_missing(db_session):
    db = db_session
    create_topics(db)

    with pytest.raises(
        ValueError,
        match="Missing topic",
    ):
        merge_duplicate_topics.merge_duplicate_topics(
            db,
            merge_map={51: 999},
            student_id=1,
        )

    assert (
        db.query(Topic)
        .filter(Topic.student_id == 1)
        .count()
        == 2
    )


def test_merge_fails_when_student_does_not_own_topics(
    db_session,
):
    db = db_session
    create_topics(db)

    with pytest.raises(
        ValueError,
        match="Missing topic",
    ):
        merge_duplicate_topics.merge_duplicate_topics(
            db,
            merge_map={51: 22},
            student_id=2,
        )

    assert (
        db.query(Topic)
        .filter(Topic.student_id == 1)
        .count()
        == 2
    )


def test_merge_rejects_same_duplicate_and_original_id(
    db_session,
):
    db = db_session

    with pytest.raises(
        ValueError,
        match="cannot be the same",
    ):
        merge_duplicate_topics.merge_duplicate_topics(
            db,
            merge_map={22: 22},
            student_id=1,
        )


# =========================================================
# TRANSACTION ROLLBACK
# =========================================================

def test_merge_rolls_back_all_changes_if_later_merge_fails(
    db_session,
):
    db = db_session

    db.add_all([
        Topic(
            id=22,
            student_id=1,
            name="Original topic 1",
        ),
        Topic(
            id=51,
            student_id=1,
            name="Duplicate topic 1",
        ),
        Topic(
            id=23,
            student_id=1,
            name="Original topic 2",
        ),
    ])

    db.add(
        QuizAttempt(
            student_id=1,
            topic_id=51,
            total_questions=10,
            correct_answers=7,
            accuracy=70.0,
        )
    )

    db.add(
        TopicSource(
            topic_id=51,
            filename="dbms.pdf",
            page=1,
            chunk_index=0,
        )
    )

    db.commit()

    with pytest.raises(
        ValueError,
        match="Missing topic",
    ):
        merge_duplicate_topics.merge_duplicate_topics(
            db,
            merge_map={
                51: 22,
                52: 23,
            },
            student_id=1,
        )

    assert (
        db.query(Topic)
        .filter(Topic.id == 51)
        .first()
        is not None
    )

    attempt = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.student_id == 1)
        .first()
    )

    assert attempt.topic_id == 51

    source = (
        db.query(TopicSource)
        .filter(TopicSource.topic_id == 51)
        .first()
    )

    assert source is not None


# =========================================================
# SCRIPT ENTRY POINT
# =========================================================

def test_script_entrypoint(
    db_session,
    monkeypatch,
    capsys,
):
    db = db_session

    # Create every topic required by the production mapping.
    topic_ids = set()

    for duplicate_id, original_id in (
        merge_duplicate_topics.MERGE_MAP.items()
    ):
        topic_ids.add(duplicate_id)
        topic_ids.add(original_id)

    for topic_id in sorted(topic_ids):
        db.add(
            Topic(
                id=topic_id,
                student_id=1,
                name=f"Topic {topic_id}",
            )
        )

    db.commit()

    # Ensure the script uses only the in-memory test database.
    monkeypatch.setattr(
        "database.SessionLocal",
        lambda: db,
    )

    script_path = (
        Path(__file__).resolve().parents[1]
        / "merge_duplicate_topics.py"
    )

    runpy.run_path(
        str(script_path),
        run_name="__main__",
    )

    output = capsys.readouterr().out

    assert "Topic migration completed." in output
    assert "Merged topics: 15" in output
    assert "Remaining topics: 15" in output

    remaining_duplicates = (
        db.query(Topic)
        .filter(
            Topic.student_id == 1,
            Topic.id.in_(
                merge_duplicate_topics.MERGE_MAP.keys()
            ),
        )
        .count()
    )

    assert remaining_duplicates == 0

    remaining_topics = (
        db.query(Topic)
        .filter(Topic.student_id == 1)
        .count()
    )

    assert remaining_topics == 15
