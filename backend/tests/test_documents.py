
import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import documents
from database import Base, get_db
from dependencies import get_current_student
from models import Student, StudyDocument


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
        username="document_test_user",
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
    app.include_router(documents.router)

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_student] = lambda: student

    with TestClient(app) as test_client:
        yield test_client, TestingSession, student

    db.close()
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_successful_document_upload(client, tmp_path, monkeypatch):
    test_client, TestingSession, student = client

    monkeypatch.setattr(documents, "UPLOAD_DIR", tmp_path)

    monkeypatch.setattr(
        documents,
        "process_document",
        lambda *args: [
            {
                "text": "Database management systems",
                "metadata": {"page": 1},
            }
        ],
    )

    monkeypatch.setattr(
        documents,
        "store_chunks",
        lambda **kwargs: 1,
    )

    response = test_client.post(
        "/documents/upload",
        data={"doc_type": "notes"},
        files={
            "file": (
                "sample.pdf",
                b"fake PDF content",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["filename"] == "sample.pdf"
    assert data["document_type"] == "notes"
    assert data["chunks_created"] == 1
    assert data["chunks_stored"] == 1

    db = TestingSession()

    saved_document = db.query(StudyDocument).filter(
        StudyDocument.student_id == student.id
    ).first()

    assert saved_document is not None
    assert saved_document.filename == "sample.pdf"

    db.close()

    uploaded_files = list(
        (tmp_path / f"student_{student.id}").glob("*.pdf")
    )

    assert len(uploaded_files) == 1


def test_upload_txt_file(client, tmp_path, monkeypatch):
    test_client, _, _ = client

    monkeypatch.setattr(documents, "UPLOAD_DIR", tmp_path)

    monkeypatch.setattr(
        documents,
        "process_document",
        lambda *args: [{"text": "Sample notes", "metadata": {}}],
    )

    monkeypatch.setattr(
        documents,
        "store_chunks",
        lambda **kwargs: 1,
    )

    response = test_client.post(
        "/documents/upload",
        data={"doc_type": "notes"},
        files={
            "file": (
                "notes.txt",
                b"Sample study notes",
                "text/plain",
            )
        },
    )

    assert response.status_code == 200
    assert response.json()["filename"] == "notes.txt"


def test_reject_invalid_document_type(client):
    test_client, _, _ = client

    response = test_client.post(
        "/documents/upload",
        data={"doc_type": "invalid"},
        files={
            "file": ("notes.txt", b"Sample notes", "text/plain")
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid document type"


def test_reject_unsupported_file_extension(client):
    test_client, _, _ = client

    response = test_client.post(
        "/documents/upload",
        data={"doc_type": "notes"},
        files={
            "file": ("notes.docx", b"Sample content", "application/octet-stream")
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Only PDF and TXT files are supported"
    )


def test_reject_empty_file(client):
    test_client, _, _ = client

    response = test_client.post(
        "/documents/upload",
        data={"doc_type": "notes"},
        files={
            "file": ("notes.txt", b"", "text/plain")
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Uploaded file is empty"


def test_reject_oversized_file(client):
    test_client, _, _ = client

    oversized_content = b"a" * (
        documents.MAX_FILE_SIZE + 1
    )

    response = test_client.post(
        "/documents/upload",
        data={"doc_type": "notes"},
        files={
            "file": (
                "large.txt",
                oversized_content,
                "text/plain",
            )
        },
    )

    assert response.status_code == 413
    assert response.json()["detail"] == (
        "Maximum upload size is 10 MB"
    )


def test_reject_document_without_readable_text(
    client,
    tmp_path,
    monkeypatch,
):
    test_client, _, student = client

    monkeypatch.setattr(documents, "UPLOAD_DIR", tmp_path)

    monkeypatch.setattr(
        documents,
        "process_document",
        lambda *args: [],
    )

    response = test_client.post(
        "/documents/upload",
        data={"doc_type": "notes"},
        files={
            "file": ("empty.pdf", b"fake PDF content", "application/pdf")
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"] == (
        "No readable text found in document"
    )

    student_dir = tmp_path / f"student_{student.id}"

    assert not list(student_dir.glob("*"))


def test_reject_invalid_search_document_type(client):
    test_client, _, _ = client

    response = test_client.get(
        "/documents/search",
        params={
            "query": "database",
            "doc_type": "invalid",
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid document type"


@pytest.mark.parametrize("top_k", [0, 11])
def test_reject_invalid_search_top_k(client, top_k):
    test_client, _, _ = client

    response = test_client.get(
        "/documents/search",
        params={
            "query": "database",
            "top_k": top_k,
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "top_k must be between 1 and 10"
    )


def test_successful_document_search(client, monkeypatch):
    test_client, _, student = client

    expected_results = [
        {
            "filename": "dbms_notes.pdf",
            "page": 1,
            "content": "A DBMS manages databases.",
            "distance": 0.25,
        }
    ]

    def mock_retrieve_context(**kwargs):
        assert kwargs["student_id"] == student.id
        assert kwargs["query"] == "What is a DBMS?"
        assert kwargs["doc_type"] == "notes"
        assert kwargs["top_k"] == 4

        return expected_results

    monkeypatch.setattr(
        documents,
        "retrieve_context",
        mock_retrieve_context,
    )

    response = test_client.get(
        "/documents/search",
        params={
            "query": "What is a DBMS?",
            "doc_type": "notes",
            "top_k": 4,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["results_count"] == 1
    assert data["results"] == expected_results


def test_upload_processing_failure_rolls_back_and_removes_file(
    client,
    tmp_path,
    monkeypatch,
):
    test_client, TestingSession, student = client

    monkeypatch.setattr(documents, "UPLOAD_DIR", tmp_path)

    def failing_process_document(*args):
        raise RuntimeError("Document processing error")

    monkeypatch.setattr(
        documents,
        "process_document",
        failing_process_document,
    )

    response = test_client.post(
        "/documents/upload",
        data={"doc_type": "notes"},
        files={
            "file": (
                "failure.txt",
                b"Sample study notes",
                "text/plain",
            )
        },
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Document processing failed: Document processing error"
    )

    student_dir = tmp_path / f"student_{student.id}"

    assert not list(student_dir.glob("*"))

    db = TestingSession()

    saved_document = db.query(StudyDocument).filter(
        StudyDocument.student_id == student.id
    ).first()

    assert saved_document is None

    db.close()


def test_search_handles_value_error(client, monkeypatch):
    test_client, _, _ = client

    def failing_retrieval(**kwargs):
        raise ValueError("Invalid search query")

    monkeypatch.setattr(
        documents,
        "retrieve_context",
        failing_retrieval,
    )

    response = test_client.get(
        "/documents/search",
        params={"query": "database"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid search query"


def test_search_handles_unexpected_exception(client, monkeypatch):
    test_client, _, _ = client

    def failing_retrieval(**kwargs):
        raise RuntimeError("Vector database unavailable")

    monkeypatch.setattr(
        documents,
        "retrieve_context",
        failing_retrieval,
    )

    response = test_client.get(
        "/documents/search",
        params={"query": "database"},
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Document retrieval failed"

