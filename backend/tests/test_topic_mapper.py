
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import topic_mapper

from database import Base
from models import Student, Topic, TopicSource


@pytest.fixture
def db_session():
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
        username="mapper_test_user",
        password_hash="test_hash",
    )

    db.add(student)
    db.commit()
    db.refresh(student)

    yield db, student

    db.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def sample_chunks():
    return [
        {
            "content": "DBMS fundamentals",
            "filename": "dbms.pdf",
            "page": 2,
            "chunk_index": 0,
        },
        {
            "content": "Relational database concepts",
            "filename": "dbms.pdf",
            "page": 1,
            "chunk_index": 1,
        },
    ]


def sample_topic_map():
    return {
        "subject": "DATABASE MANAGEMENT SYSTEMS",
        "topics": [
            {
                "name": "DBMS Fundamentals",
                "source_ids": ["SOURCE_1"],
                "subtopics": [
                    {
                        "name": "Database Concepts",
                        "source_ids": ["SOURCE_1", "SOURCE_2"],
                    }
                ],
            }
        ],
    }


# --------------------------------------------------
# retrieve_all_syllabus_chunks tests
# --------------------------------------------------

def test_retrieve_syllabus_chunks_when_collection_empty(
    monkeypatch,
):
    class FakeCollection:
        def count(self):
            return 0

    monkeypatch.setattr(
        topic_mapper,
        "get_student_collection",
        lambda student_id: FakeCollection(),
    )

    assert topic_mapper.retrieve_all_syllabus_chunks(1) == []


def test_retrieve_syllabus_chunks_filters_and_sorts(
    monkeypatch,
):
    class FakeCollection:
        def count(self):
            return 3

        def get(self, **kwargs):
            assert kwargs["where"]["$and"] == [
                {"student_id": 1},
                {"doc_type": "syllabus"},
            ]

            return {
                "documents": [
                    "Second page",
                    "First page",
                    "Second page",
                ],
                "metadatas": [
                    {
                        "filename": "dbms.pdf",
                        "page": 2,
                        "chunk_index": 0,
                    },
                    {
                        "filename": "dbms.pdf",
                        "page": 1,
                        "chunk_index": 1,
                    },
                    {
                        "filename": "dbms.pdf",
                        "page": 2,
                        "chunk_index": 0,
                    },
                ],
            }

    monkeypatch.setattr(
        topic_mapper,
        "get_student_collection",
        lambda student_id: FakeCollection(),
    )

    result = topic_mapper.retrieve_all_syllabus_chunks(1)

    assert len(result) == 2

    assert result[0]["page"] == 1
    assert result[1]["page"] == 2

    assert result[0]["content"] == "First page"
    assert result[1]["content"] == "Second page"


def test_retrieve_syllabus_chunks_uses_default_chunk_index(
    monkeypatch,
):
    class FakeCollection:
        def count(self):
            return 1

        def get(self, **kwargs):
            return {
                "documents": ["Syllabus content"],
                "metadatas": [
                    {
                        "filename": "syllabus.pdf",
                        "page": 1,
                    }
                ],
            }

    monkeypatch.setattr(
        topic_mapper,
        "get_student_collection",
        lambda student_id: FakeCollection(),
    )

    result = topic_mapper.retrieve_all_syllabus_chunks(1)

    assert result[0]["chunk_index"] == 0


# --------------------------------------------------
# save_topic_map tests
# --------------------------------------------------

def test_save_topic_map_creates_parent_and_subtopic(
    db_session,
):
    db, student = db_session

    result = topic_mapper.save_topic_map(
        student.id,
        sample_topic_map(),
        sample_chunks(),
        db,
    )

    assert result["subject"] == "DATABASE MANAGEMENT SYSTEMS"
    assert result["total_topics"] == 1
    assert result["total_subtopics"] == 1

    topics = db.query(Topic).filter(
        Topic.student_id == student.id
    ).all()

    assert len(topics) == 2

    parent = next(
        topic for topic in topics
        if topic.parent_topic is None
    )

    child = next(
        topic for topic in topics
        if topic.parent_topic is not None
    )

    assert parent.name == "DBMS Fundamentals"
    assert child.name == "Database Concepts"
    assert child.parent_topic == parent.name


def test_save_topic_map_creates_source_citations(
    db_session,
):
    db, student = db_session

    topic_mapper.save_topic_map(
        student.id,
        sample_topic_map(),
        sample_chunks(),
        db,
    )

    parent = db.query(Topic).filter_by(
        student_id=student.id,
        name="DBMS Fundamentals",
    ).first()

    sources = db.query(TopicSource).filter_by(
        topic_id=parent.id
    ).all()

    assert len(sources) == 1
    assert sources[0].filename == "dbms.pdf"
    assert sources[0].page == 2
    assert sources[0].chunk_index == 0


def test_save_topic_map_removes_duplicate_source_references(
    db_session,
):
    db, student = db_session

    topic_map = {
        "subject": "DBMS",
        "topics": [
            {
                "name": "DBMS Fundamentals",
                "source_ids": ["SOURCE_1", "SOURCE_1"],
                "subtopics": [],
            }
        ],
    }

    topic_mapper.save_topic_map(
        student.id,
        topic_map,
        sample_chunks(),
        db,
    )

    topic = db.query(Topic).filter_by(
        student_id=student.id,
        name="DBMS Fundamentals",
    ).first()

    sources = db.query(TopicSource).filter_by(
        topic_id=topic.id
    ).all()

    assert len(sources) == 1


def test_save_topic_map_reuses_existing_topic(
    db_session,
):
    db, student = db_session

    existing = Topic(
        student_id=student.id,
        name="DBMS Fundamentals",
        exam_frequency=5,
    )

    db.add(existing)
    db.commit()
    db.refresh(existing)

    existing_id = existing.id

    result = topic_mapper.save_topic_map(
        student.id,
        sample_topic_map(),
        sample_chunks(),
        db,
    )

    parent = db.query(Topic).filter_by(
        student_id=student.id,
        name="DBMS Fundamentals",
    ).all()

    assert len(parent) == 1
    assert parent[0].id == existing_id
    assert parent[0].exam_frequency == 5
    assert result["total_topics"] == 1


def test_save_topic_map_matches_names_case_insensitively(
    db_session,
):
    db, student = db_session

    existing = Topic(
        student_id=student.id,
        name="dbms fundamentals",
    )

    db.add(existing)
    db.commit()
    db.refresh(existing)

    existing_id = existing.id

    topic_map = {
        "subject": "DBMS",
        "topics": [
            {
                "name": "DBMS FUNDAMENTALS",
                "source_ids": ["SOURCE_1"],
                "subtopics": [],
            }
        ],
    }

    topic_mapper.save_topic_map(
        student.id,
        topic_map,
        sample_chunks(),
        db,
    )

    topics = db.query(Topic).filter_by(
        student_id=student.id
    ).all()

    assert len(topics) == 1
    assert topics[0].id == existing_id


def test_save_topic_map_replaces_old_sources(
    db_session,
):
    db, student = db_session

    topic = Topic(
        student_id=student.id,
        name="DBMS Fundamentals",
    )

    db.add(topic)
    db.flush()

    db.add(
        TopicSource(
            topic_id=topic.id,
            filename="old.pdf",
            page=10,
            chunk_index=3,
        )
    )

    db.commit()

    topic_map = {
        "subject": "DBMS",
        "topics": [
            {
                "name": "DBMS Fundamentals",
                "source_ids": ["SOURCE_1"],
                "subtopics": [],
            }
        ],
    }

    topic_mapper.save_topic_map(
        student.id,
        topic_map,
        sample_chunks(),
        db,
    )

    sources = db.query(TopicSource).filter_by(
        topic_id=topic.id
    ).all()

    assert len(sources) == 1
    assert sources[0].filename == "dbms.pdf"
    assert sources[0].page == 2


def test_save_topic_map_skips_empty_topic_names(
    db_session,
):
    db, student = db_session

    topic_map = {
        "subject": "DBMS",
        "topics": [
            {
                "name": "   ",
                "source_ids": [],
                "subtopics": [],
            }
        ],
    }

    result = topic_mapper.save_topic_map(
        student.id,
        topic_map,
        sample_chunks(),
        db,
    )

    assert result["total_topics"] == 0
    assert db.query(Topic).filter_by(
        student_id=student.id
    ).count() == 0


def test_save_topic_map_skips_empty_subtopic_names(
    db_session,
):
    db, student = db_session

    topic_map = {
        "subject": "DBMS",
        "topics": [
            {
                "name": "DBMS Fundamentals",
                "source_ids": ["SOURCE_1"],
                "subtopics": [
                    {
                        "name": "   ",
                        "source_ids": [],
                    }
                ],
            }
        ],
    }

    result = topic_mapper.save_topic_map(
        student.id,
        topic_map,
        sample_chunks(),
        db,
    )

    assert result["total_topics"] == 1
    assert result["total_subtopics"] == 0


def test_save_topic_map_isolates_students(
    db_session,
):
    db, student = db_session

    other_student = Student(
        username="other_mapper_user",
        password_hash="test_hash",
    )

    db.add(other_student)
    db.commit()
    db.refresh(other_student)

    db.add(
        Topic(
            student_id=other_student.id,
            name="DBMS Fundamentals",
        )
    )
    db.commit()

    topic_mapper.save_topic_map(
        student.id,
        sample_topic_map(),
        sample_chunks(),
        db,
    )

    own_topics = db.query(Topic).filter_by(
        student_id=student.id
    ).all()

    other_topics = db.query(Topic).filter_by(
        student_id=other_student.id
    ).all()

    assert len(own_topics) == 2
    assert len(other_topics) == 1


def test_save_topic_map_rolls_back_on_commit_failure(
    db_session,
    monkeypatch,
):
    db, student = db_session

    def failing_commit():
        raise RuntimeError("Commit failed")

    monkeypatch.setattr(db, "commit", failing_commit)

    with pytest.raises(RuntimeError, match="Commit failed"):
        topic_mapper.save_topic_map(
            student.id,
            sample_topic_map(),
            sample_chunks(),
            db,
        )

    assert db.query(Topic).filter_by(
        student_id=student.id
    ).count() == 0

    assert db.query(TopicSource).count() == 0


# --------------------------------------------------
# generate_and_save_topic_map tests
# --------------------------------------------------

def test_generate_topic_map_without_syllabus(
    db_session,
    monkeypatch,
):
    db, student = db_session

    monkeypatch.setattr(
        topic_mapper,
        "retrieve_all_syllabus_chunks",
        lambda student_id: [],
    )

    with pytest.raises(
        ValueError,
        match="No syllabus documents found",
    ):
        topic_mapper.generate_and_save_topic_map(
            student.id,
            db,
        )


def test_generate_topic_map_when_llm_returns_no_topics(
    db_session,
    monkeypatch,
):
    db, student = db_session

    monkeypatch.setattr(
        topic_mapper,
        "retrieve_all_syllabus_chunks",
        lambda student_id: sample_chunks(),
    )

    monkeypatch.setattr(
        topic_mapper,
        "generate_topic_map",
        lambda chunks: {"subject": "DBMS", "topics": []},
    )

    with pytest.raises(
        ValueError,
        match="No syllabus topics could be extracted",
    ):
        topic_mapper.generate_and_save_topic_map(
            student.id,
            db,
        )


def test_generate_topic_map_rejects_missing_topic_citations(
    db_session,
    monkeypatch,
):
    db, student = db_session

    monkeypatch.setattr(
        topic_mapper,
        "retrieve_all_syllabus_chunks",
        lambda student_id: sample_chunks(),
    )

    monkeypatch.setattr(
        topic_mapper,
        "generate_topic_map",
        lambda chunks: {
            "subject": "DBMS",
            "topics": [
                {
                    "name": "DBMS",
                    "source_ids": [],
                    "subtopics": [],
                }
            ],
        },
    )

    with pytest.raises(
        ValueError,
        match="Topic has no source citations",
    ):
        topic_mapper.generate_and_save_topic_map(
            student.id,
            db,
        )


def test_generate_topic_map_rejects_invalid_topic_source(
    db_session,
    monkeypatch,
):
    db, student = db_session

    monkeypatch.setattr(
        topic_mapper,
        "retrieve_all_syllabus_chunks",
        lambda student_id: sample_chunks(),
    )

    monkeypatch.setattr(
        topic_mapper,
        "generate_topic_map",
        lambda chunks: {
            "subject": "DBMS",
            "topics": [
                {
                    "name": "DBMS",
                    "source_ids": ["SOURCE_99"],
                    "subtopics": [],
                }
            ],
        },
    )

    with pytest.raises(
        ValueError,
        match="Invalid source reference",
    ):
        topic_mapper.generate_and_save_topic_map(
            student.id,
            db,
        )


def test_generate_topic_map_rejects_missing_subtopic_citations(
    db_session,
    monkeypatch,
):
    db, student = db_session

    monkeypatch.setattr(
        topic_mapper,
        "retrieve_all_syllabus_chunks",
        lambda student_id: sample_chunks(),
    )

    monkeypatch.setattr(
        topic_mapper,
        "generate_topic_map",
        lambda chunks: {
            "subject": "DBMS",
            "topics": [
                {
                    "name": "DBMS",
                    "source_ids": ["SOURCE_1"],
                    "subtopics": [
                        {
                            "name": "Database Concepts",
                            "source_ids": [],
                        }
                    ],
                }
            ],
        },
    )

    with pytest.raises(
        ValueError,
        match="Subtopic has no source citations",
    ):
        topic_mapper.generate_and_save_topic_map(
            student.id,
            db,
        )


def test_generate_topic_map_rejects_invalid_subtopic_source(
    db_session,
    monkeypatch,
):
    db, student = db_session

    monkeypatch.setattr(
        topic_mapper,
        "retrieve_all_syllabus_chunks",
        lambda student_id: sample_chunks(),
    )

    monkeypatch.setattr(
        topic_mapper,
        "generate_topic_map",
        lambda chunks: {
            "subject": "DBMS",
            "topics": [
                {
                    "name": "DBMS",
                    "source_ids": ["SOURCE_1"],
                    "subtopics": [
                        {
                            "name": "Database Concepts",
                            "source_ids": ["SOURCE_99"],
                        }
                    ],
                }
            ],
        },
    )

    with pytest.raises(
        ValueError,
        match="Invalid source reference",
    ):
        topic_mapper.generate_and_save_topic_map(
            student.id,
            db,
        )


def test_generate_topic_map_success(
    db_session,
    monkeypatch,
):
    db, student = db_session

    chunks = sample_chunks()
    topic_map = sample_topic_map()

    monkeypatch.setattr(
        topic_mapper,
        "retrieve_all_syllabus_chunks",
        lambda student_id: chunks,
    )

    monkeypatch.setattr(
        topic_mapper,
        "generate_topic_map",
        lambda received_chunks: topic_map,
    )

    result = topic_mapper.generate_and_save_topic_map(
        student.id,
        db,
    )

    assert result["subject"] == "DATABASE MANAGEMENT SYSTEMS"
    assert result["total_topics"] == 1
    assert result["total_subtopics"] == 1
