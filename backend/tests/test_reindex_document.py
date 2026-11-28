
import runpy
from pathlib import Path

import pytest

import ingestion
import rag_engine
import reindex_document


class FakeCollection:
    def __init__(self, old_ids=None):
        self.records = list(old_ids or [])
        self.get_calls = []
        self.delete_calls = []

    def get(self, **kwargs):
        self.get_calls.append(kwargs)

        return {
            "ids": list(self.records),
            "metadatas": [
                {"filename": "dbms.pdf"}
                for _ in self.records
            ],
        }

    def delete(self, ids):
        self.delete_calls.append(ids)

        self.records = [
            record_id
            for record_id in self.records
            if record_id not in ids
        ]

    def count(self):
        return len(self.records)


# =========================================================
# FIXTURE
# =========================================================

@pytest.fixture
def setup_reindex(monkeypatch, tmp_path):
    pdf_file = tmp_path / "dbms.pdf"
    pdf_file.write_text("Test PDF placeholder")

    collection = FakeCollection([
        "old-id-1",
        "old-id-2",
    ])

    chunks = [
        {
            "text": "DBMS fundamentals",
            "metadata": {
                "filename": "dbms.pdf",
                "doc_type": "notes",
                "page": 1,
                "chunk_index": 0,
            },
        },
        {
            "text": "Database normalization",
            "metadata": {
                "filename": "dbms.pdf",
                "doc_type": "notes",
                "page": 2,
                "chunk_index": 0,
            },
        },
    ]

    calls = {
        "processed": [],
        "stored": [],
    }

    def fake_process_document(path, filename, doc_type):
        calls["processed"].append(
            (path, filename, doc_type)
        )
        return chunks

    def fake_store_chunks(student_id, chunks):
        calls["stored"].append(
            (student_id, chunks)
        )

        new_ids = reindex_document.generate_chunk_ids(
            student_id,
            chunks,
        )

        collection.records.extend(
            record_id
            for record_id in new_ids
            if record_id not in collection.records
        )

        return len(chunks)

    monkeypatch.setattr(
        reindex_document,
        "process_document",
        fake_process_document,
    )

    monkeypatch.setattr(
        reindex_document,
        "store_chunks",
        fake_store_chunks,
    )

    monkeypatch.setattr(
        reindex_document,
        "get_student_collection",
        lambda student_id: collection,
    )

    return pdf_file, collection, chunks, calls


# =========================================================
# CHUNK ID GENERATION
# =========================================================

def test_generate_chunk_ids_are_deterministic():
    chunks = [
        {
            "text": "DBMS fundamentals",
            "metadata": {
                "filename": "dbms.pdf",
                "doc_type": "notes",
                "page": 1,
                "chunk_index": 0,
            },
        }
    ]

    first = reindex_document.generate_chunk_ids(
        1,
        chunks,
    )

    second = reindex_document.generate_chunk_ids(
        1,
        chunks,
    )

    assert first == second
    assert len(first) == 1


# =========================================================
# SUCCESSFUL REINDEXING
# =========================================================

def test_reindex_success(setup_reindex):
    pdf_file, collection, chunks, calls = setup_reindex

    result = reindex_document.reindex_document(
        pdf_file,
        "dbms.pdf",
    )

    expected_ids = reindex_document.generate_chunk_ids(
        1,
        chunks,
    )

    assert result["generated_chunks"] == 2
    assert result["stored_chunks"] == 2
    assert result["removed_chunks"] == 2
    assert result["remaining_chunks"] == 2

    assert calls["processed"]
    assert len(calls["stored"]) == 1

    assert collection.delete_calls == [
        ["old-id-1", "old-id-2"]
    ]

    assert set(collection.records) == set(expected_ids)


# =========================================================
# VALIDATION
# =========================================================

def test_reindex_rejects_missing_file(setup_reindex):
    _, collection, _, calls = setup_reindex

    with pytest.raises(FileNotFoundError):
        reindex_document.reindex_document(
            Path("/missing/dbms.pdf"),
            "dbms.pdf",
        )

    assert calls["processed"] == []
    assert calls["stored"] == []
    assert collection.delete_calls == []


def test_reindex_rejects_empty_chunks(
    setup_reindex,
    monkeypatch,
):
    pdf_file, collection, _, calls = setup_reindex

    monkeypatch.setattr(
        reindex_document,
        "process_document",
        lambda *args: [],
    )

    with pytest.raises(
        ValueError,
        match="No chunks generated",
    ):
        reindex_document.reindex_document(
            pdf_file,
            "dbms.pdf",
        )

    assert calls["stored"] == []
    assert collection.delete_calls == []
    assert collection.records == [
        "old-id-1",
        "old-id-2",
    ]


# =========================================================
# STORAGE FAILURE HANDLING
# =========================================================

def test_reindex_preserves_old_vectors_when_storage_fails(
    setup_reindex,
    monkeypatch,
):
    pdf_file, collection, _, calls = setup_reindex

    def failing_store(student_id, chunks):
        calls["stored"].append(
            (student_id, chunks)
        )
        raise RuntimeError("Storage failed")

    monkeypatch.setattr(
        reindex_document,
        "store_chunks",
        failing_store,
    )

    with pytest.raises(
        RuntimeError,
        match="Storage failed",
    ):
        reindex_document.reindex_document(
            pdf_file,
            "dbms.pdf",
        )

    assert collection.delete_calls == []
    assert collection.records == [
        "old-id-1",
        "old-id-2",
    ]


def test_reindex_preserves_old_vectors_on_count_mismatch(
    setup_reindex,
    monkeypatch,
):
    pdf_file, collection, _, calls = setup_reindex

    def incorrect_store(student_id, chunks):
        calls["stored"].append(
            (student_id, chunks)
        )
        return 0

    monkeypatch.setattr(
        reindex_document,
        "store_chunks",
        incorrect_store,
    )

    with pytest.raises(
        RuntimeError,
        match="count mismatch",
    ):
        reindex_document.reindex_document(
            pdf_file,
            "dbms.pdf",
        )

    assert collection.delete_calls == []
    assert collection.records == [
        "old-id-1",
        "old-id-2",
    ]


# =========================================================
# EXISTING VECTOR PRESERVATION
# =========================================================

def test_reindex_preserves_matching_existing_ids(
    setup_reindex,
):
    pdf_file, collection, chunks, _ = setup_reindex

    matching_id = reindex_document.generate_chunk_ids(
        1,
        chunks,
    )[0]

    collection.records.append(matching_id)

    result = reindex_document.reindex_document(
        pdf_file,
        "dbms.pdf",
    )

    assert result["removed_chunks"] == 2
    assert matching_id in collection.records
    assert collection.count() == 2


def test_reindex_does_not_delete_when_no_old_records(
    setup_reindex,
):
    pdf_file, collection, _, _ = setup_reindex

    collection.records = []

    result = reindex_document.reindex_document(
        pdf_file,
        "dbms.pdf",
    )

    assert result["removed_chunks"] == 0
    assert collection.delete_calls == []
    assert collection.count() == 2


# =========================================================
# MAIN FUNCTION
# =========================================================

def test_main_uses_exact_configured_pdf(
    setup_reindex,
    monkeypatch,
):
    pdf_file, _, _, _ = setup_reindex

    monkeypatch.setattr(
        reindex_document,
        "UPLOAD_DIR",
        pdf_file.parent,
    )

    monkeypatch.setattr(
        reindex_document,
        "FILENAME",
        pdf_file.name,
    )

    result = reindex_document.main()

    assert result["stored_chunks"] == 2


# =========================================================
# SCRIPT ENTRY POINT
# =========================================================

def test_script_main_entrypoint(
    monkeypatch,
    tmp_path,
    capsys,
):
    upload_dir = (
        tmp_path
        / "storage"
        / "uploads"
        / "student_1"
    )

    upload_dir.mkdir(parents=True)

    pdf_file = (
        upload_dir
        / "GapFinder_DBMS_Sample_Study_Material.pdf"
    )

    pdf_file.write_text("Temporary PDF placeholder")

    collection = FakeCollection()

    chunks = [
        {
            "text": "DBMS fundamentals",
            "metadata": {
                "filename": pdf_file.name,
                "doc_type": "notes",
                "page": 1,
                "chunk_index": 0,
            },
        }
    ]

    original_resolve = Path.resolve

    def safe_resolve(path, *args, **kwargs):
        if path.name == "reindex_document.py":
            return tmp_path / "backend" / "reindex_document.py"

        return original_resolve(path, *args, **kwargs)

    monkeypatch.setattr(
        Path,
        "resolve",
        safe_resolve,
    )

    monkeypatch.setattr(
        ingestion,
        "process_document",
        lambda *args: chunks,
    )

    def fake_store_chunks(student_id, chunks):
        new_ids = reindex_document.generate_chunk_ids(
            student_id,
            chunks,
        )

        collection.records.extend(
            record_id
            for record_id in new_ids
            if record_id not in collection.records
        )

        return len(chunks)

    monkeypatch.setattr(
        rag_engine,
        "get_student_collection",
        lambda student_id: collection,
    )

    monkeypatch.setattr(
        rag_engine,
        "store_chunks",
        fake_store_chunks,
    )

    script_path = (
        Path(__file__).resolve().parents[1]
        / "reindex_document.py"
    )

    runpy.run_path(
        str(script_path),
        run_name="__main__",
    )

    captured = capsys.readouterr()

    assert "New chunks generated: 1" in captured.out
    assert "New chunks stored: 1" in captured.out
    assert collection.count() == 1
