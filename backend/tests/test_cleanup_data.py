
import runpy
from pathlib import Path

import cleanup_test_data
import rag_engine


class FakeCollection:
    def __init__(self, records):
        self.records = records
        self.delete_calls = []

    def delete(self, where):
        self.delete_calls.append(where)

        filename = where.get("filename")

        self.records = [
            record
            for record in self.records
            if record["metadata"].get("filename") != filename
        ]

    def count(self):
        return len(self.records)


def create_record(record_id, filename):
    return {
        "id": record_id,
        "metadata": {"filename": filename},
    }


def test_cleanup_removes_only_matching_test_document():
    collection = FakeCollection([
        create_record("id1", "demo_notes.txt"),
        create_record("id2", "dbms_notes.pdf"),
        create_record("id3", "demo_notes.txt"),
    ])

    result = cleanup_test_data.cleanup_test_document(collection)

    assert result == 1
    assert collection.count() == 1
    assert collection.delete_calls == [
        {"filename": "demo_notes.txt"}
    ]
    assert collection.records[0]["id"] == "id2"


def test_cleanup_handles_no_matching_document():
    collection = FakeCollection([
        create_record("id1", "dbms_notes.pdf"),
    ])

    result = cleanup_test_data.cleanup_test_document(collection)

    assert result == 1
    assert collection.count() == 1


def test_cleanup_handles_empty_collection():
    collection = FakeCollection([])

    result = cleanup_test_data.cleanup_test_document(collection)

    assert result == 0
    assert collection.count() == 0


def test_cleanup_supports_custom_filename():
    collection = FakeCollection([
        create_record("id1", "temporary.txt"),
        create_record("id2", "dbms_notes.pdf"),
    ])

    result = cleanup_test_data.cleanup_test_document(
        collection,
        filename="temporary.txt",
    )

    assert result == 1
    assert collection.delete_calls == [
        {"filename": "temporary.txt"}
    ]


def test_cleanup_prints_confirmation(capsys):
    collection = FakeCollection([
        create_record("id1", "demo_notes.txt"),
        create_record("id2", "dbms_notes.pdf"),
    ])

    cleanup_test_data.cleanup_test_document(collection)

    captured = capsys.readouterr()

    assert "Old demo test document removed." in captured.out
    assert "Remaining chunks: 1" in captured.out


def test_main_uses_student_collection(monkeypatch):
    collection = FakeCollection([
        create_record("id1", "demo_notes.txt"),
        create_record("id2", "dbms_notes.pdf"),
    ])

    requested_students = []

    def fake_get_student_collection(student_id):
        requested_students.append(student_id)
        return collection

    monkeypatch.setattr(
        cleanup_test_data,
        "get_student_collection",
        fake_get_student_collection,
    )

    result = cleanup_test_data.main()

    assert requested_students == [1]
    assert result == 1
    assert collection.count() == 1


def test_script_main_entrypoint(monkeypatch, capsys):
    collection = FakeCollection([
        create_record("id1", "demo_notes.txt"),
        create_record("id2", "dbms_notes.pdf"),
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
        / "cleanup_test_data.py"
    )

    runpy.run_path(
        str(script_path),
        run_name="__main__",
    )

    captured = capsys.readouterr()

    assert requested_students == [1]
    assert "Old demo test document removed." in captured.out
    assert collection.count() == 1
