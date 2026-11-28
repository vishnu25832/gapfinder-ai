
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Float,
    ForeignKey,
    DateTime
)

from database import Base


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc)
    )


class StudyDocument(Base):
    __tablename__ = "study_documents"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"))
    filename = Column(String(255), nullable=False)
    doc_type = Column(String(50), nullable=False)
    uploaded_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc)
    )


class Topic(Base):
    __tablename__ = "topics"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"))
    name = Column(String(255), nullable=False)
    parent_topic = Column(String(255), nullable=True)
    exam_frequency = Column(Integer, default=0)


class QuizSession(Base):
    __tablename__ = "quiz_sessions"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(
        Integer,
        ForeignKey("students.id"),
        nullable=False
    )
    topic_id = Column(
        Integer,
        ForeignKey("topics.id"),
        nullable=False
    )
    difficulty = Column(String(20), default="medium")
    total_questions = Column(Integer, default=0)
    status = Column(String(20), default="pending")
    created_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc)
    )


class QuizQuestion(Base):
    __tablename__ = "quiz_questions"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(
        Integer,
        ForeignKey("quiz_sessions.id"),
        nullable=False
    )
    topic_id = Column(
        Integer,
        ForeignKey("topics.id"),
        nullable=False
    )

    question = Column(Text, nullable=False)
    option_a = Column(String(500), nullable=False)
    option_b = Column(String(500), nullable=False)
    option_c = Column(String(500), nullable=False)
    option_d = Column(String(500), nullable=False)

    correct_answer = Column(String(1), nullable=False)
    explanation = Column(Text, nullable=False)
    difficulty = Column(String(20), default="medium")


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"))
    topic_id = Column(Integer, ForeignKey("topics.id"))
    total_questions = Column(Integer, default=0)
    correct_answers = Column(Integer, default=0)
    accuracy = Column(Float, default=0.0)
    attempted_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc)
    )


class QuizResponse(Base):
    __tablename__ = "quiz_responses"

    id = Column(Integer, primary_key=True, index=True)
    attempt_id = Column(
        Integer,
        ForeignKey("quiz_attempts.id"),
        nullable=False
    )
    question_id = Column(
        Integer,
        ForeignKey("quiz_questions.id"),
        nullable=False
    )

    selected_answer = Column(String(1), nullable=False)
    is_correct = Column(Integer, default=0)


class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"))
    token = Column(String(255), unique=True, nullable=False)
    created_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc)
    )


class TopicSource(Base):
    __tablename__ = "topic_sources"

    id = Column(Integer, primary_key=True, index=True)
    topic_id = Column(
        Integer,
        ForeignKey("topics.id"),
        nullable=False
    )
    filename = Column(String(255), nullable=False)
    page = Column(Integer, nullable=False)
    chunk_index = Column(Integer, nullable=True)
