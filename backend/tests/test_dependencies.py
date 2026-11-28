
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import dependencies
from models import Student, UserSession


class FakeQuery:
    def __init__(self, model, results):
        self.model = model
        self.results = results

    def filter(self, condition):
        return self

    def first(self):
        return self.results.get(self.model)


class FakeDB:
    def __init__(self, results):
        self.results = results

    def query(self, model):
        return FakeQuery(model, self.results)


def test_get_current_student_success():
    student = SimpleNamespace(id=1, username="demo")

    session = SimpleNamespace(
        token="valid-token",
        student_id=1
    )

    db = FakeDB({
        UserSession: session,
        Student: student
    })

    credentials = SimpleNamespace(
        credentials="valid-token"
    )

    result = dependencies.get_current_student(
        credentials=credentials,
        db=db
    )

    assert result is student


def test_get_current_student_invalid_session():
    db = FakeDB({
        UserSession: None,
        Student: None
    })

    credentials = SimpleNamespace(
        credentials="invalid-token"
    )

    with pytest.raises(HTTPException) as exc_info:
        dependencies.get_current_student(
            credentials=credentials,
            db=db
        )

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid or expired session"


def test_get_current_student_missing_student():
    session = SimpleNamespace(
        token="valid-token",
        student_id=999
    )

    db = FakeDB({
        UserSession: session,
        Student: None
    })

    credentials = SimpleNamespace(
        credentials="valid-token"
    )

    with pytest.raises(HTTPException) as exc_info:
        dependencies.get_current_student(
            credentials=credentials,
            db=db
        )

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Student account not found"
