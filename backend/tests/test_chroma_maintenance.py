
import runpy
from pathlib import Path

import pytest

import deduplicate_chroma
import rag_engine


class FakeCollection:
    def __init__(self, records):
        self.records = records
        self.get_calls = []
        self.delete_calls = []

    def get(self, **kwargs):
        self.get_calls.append(kwargs)

        return {
            "ids": [
                record["id"] for record in self.records
            ],
            "documents": [
                record["document"] for record in self.records
            ],
            "metadatas": [
                record["metadata"] for record in self.records
            ],
        }

    def delete(self, ids):
        self.delete_calls.append(ids)

        self.records = [
            record
            for record in self.records
            if record["id"] not in ids
        ]

    def count(self):
        return len(self.records)


def create_record(
    record_id,
    document,
    student_id=1,
    doc_type="notes",
    filename="dbms.pdf",
    page=1,
    chunk_index=0,
):
    return {
        "id": record_id,
        "document": document,
        "metadata": {
            "student_id": student_id,
            "doc_type": doc_type,
            "filename": filename,
            "page": page,
            "chunk_index": chunk_index,
        },
    }


def test_deduplicate_collection_removes_duplicate_records():
    collection = FakeCollection([
        create_record("id1", "DBMS fundamentals"),
        create_record("id2", "DBMS fundamentals"),
        create_record("id3", "Database normalization"),
        create_record("id4", "DBMS fundamentals"),
    ])

    result = deduplicate_chroma.deduplicate_collection(
        collection
    )

    assert result == {
        "total_records": 4,
        "unique_records": 2,
        "removed_records": 2,
        "remaining_records": 2,
    }

    assert collection.delete_calls == [
        ["id2", "id4"]
    ]

    assert collection.count() == 2


def test_deduplicate_collection_does_not_delete_unique_records():
    collection = FakeCollection([
        create_record("id1", "DBMS fundamentals"),
        create_record(
            "id2",
            "Database normalization",
            page=2,
        ),
    ])

    result = deduplicate_chroma.deduplicate_collection(
        collection
    )

    assert result == {
        "total_records": 2,
        "unique_records": 2,
        "removed_records": 0,
        "remaining_records": 2,
    }

    assert collection.delete_calls == []


def test_deduplicate_collection_handles_empty_collection():
    collection = FakeCollection([])

    result = deduplicate_chroma.deduplicate_collection(
        collection
    )

    assert result == {
        "total_records": 0,
        "unique_records": 0,
        "removed_records": 0,
        "remaining_records": 0,
    }

    assert collection.delete_calls == []


@pytest.mark.parametrize(
    "different_metadata",
    [
        {"student_id": 2},
        {"doc_type": "syllabus"},
        {"filename": "os.pdf"},
        {"page": 2},
        {"chunk_index": 1},
    ],
)
def test_different_metadata_is_not_treated_as_duplicate(
    different_metadata,
):
    first = create_record(
        "id1",
        "DBMS fundamentals",
    )

    second_metadata = first["metadata"].copy()
    second_metadata.update(different_metadata)

    second = {
        "id": "id2",
        "document": "DBMS fundamentals",
        "metadata": second_metadata,
    }

    collection = FakeCollection([first, second])

    result = deduplicate_chroma.deduplicate_collection(
        collection
    )

    assert result["unique_records"] == 2
    assert result["removed_records"] == 0
    assert collection.delete_calls == []


def test_deduplicate_collection_requests_required_fields():
    collection = FakeCollection([
        create_record("id1", "DBMS fundamentals"),
    ])

    deduplicate_chroma.deduplicate_collection(collection)

    assert collection.get_calls == [
        {"include": ["documents", "metadatas"]}
    ]


def test_main_uses_student_collection(monkeypatch):
    collection = FakeCollection([
        create_record("id1", "DBMS fundamentals"),
    ])

    requested_students = []

    def fake_get_student_collection(student_id):
        requested_students.append(student_id)
        return collection

    monkeypatch.setattr(
        deduplicate_chroma,
        "get_student_collection",
        fake_get_student_collection,
    )

    result = deduplicate_chroma.main()

    assert requested_students == [1]
    assert result["total_records"] == 1
    assert result["removed_records"] == 0


def test_script_main_entrypoint(monkeypatch, capsys):
    collection = FakeCollection([
        create_record("id1", "DBMS fundamentals"),
    ])

    requested_students = []

    def fake_get_student_collection(student_id):
        requested_students.append(student_id)
        return collection

    monkeypatch.setattr(
        rag_engine,
        "get_student_collection",
        fake_get_student_collection,
    )

    script_path = (
        Path(__file__).resolve().parents[1]
        / "deduplicate_chroma.py"
    )

    runpy.run_path(
        str(script_path),
        run_name="__main__",
    )

    captured = capsys.readouterr()

    assert requested_students == [1]
    assert "Deduplication completed." in captured.out
    assert collection.count() == 1
