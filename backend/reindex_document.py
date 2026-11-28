
from pathlib import Path
import hashlib

from ingestion import process_document
from rag_engine import get_student_collection, store_chunks


UPLOAD_DIR = (
    Path(__file__).resolve().parent.parent
    / "storage" / "uploads" / "student_1"
)

STUDENT_ID = 1
FILENAME = "GapFinder_DBMS_Sample_Study_Material.pdf"
DOC_TYPE = "notes"


def generate_chunk_ids(student_id, chunks):
    """Generate the same deterministic IDs used by store_chunks."""

    ids = []

    for chunk in chunks:
        metadata = chunk["metadata"]

        unique_key = (
            f"{student_id}|"
            f"{metadata['doc_type']}|"
            f"{metadata['filename']}|"
            f"{metadata['page']}|"
            f"{metadata['chunk_index']}|"
            f"{chunk['text']}"
        )

        chunk_id = hashlib.sha256(
            unique_key.encode("utf-8")
        ).hexdigest()

        ids.append(chunk_id)

    return ids


def reindex_document(
    file_path,
    filename,
    student_id=STUDENT_ID,
    doc_type=DOC_TYPE,
):
    """Safely replace obsolete vectors after storing new chunks."""

    file_path = Path(file_path)

    if not file_path.is_file():
        raise FileNotFoundError(
            f"Uploaded PDF not found: {file_path}"
        )

    chunks = process_document(
        str(file_path),
        filename,
        doc_type,
    )

    if not chunks:
        raise ValueError(
            "No chunks generated. Existing vectors were preserved."
        )

    collection = get_student_collection(student_id)

    # Capture existing IDs before storing replacements.
    old_records = collection.get(
        where={"filename": filename},
        include=["metadatas"],
    )

    old_ids = old_records["ids"]

    print("New chunks generated:", len(chunks))

    # Store replacements before deleting old vectors.
    stored = store_chunks(
        student_id=student_id,
        chunks=chunks,
    )

    if stored != len(chunks):
        raise RuntimeError(
            "Chunk storage count mismatch. "
            "Existing vectors were preserved."
        )

    new_ids = set(
        generate_chunk_ids(student_id, chunks)
    )

    # Preserve IDs reused by the new chunks.
    obsolete_ids = [
        record_id
        for record_id in old_ids
        if record_id not in new_ids
    ]

    if obsolete_ids:
        collection.delete(ids=obsolete_ids)

    print("New chunks stored:", stored)
    print("Obsolete chunks removed:", len(obsolete_ids))
    print("Total collection chunks:", collection.count())

    return {
        "generated_chunks": len(chunks),
        "stored_chunks": stored,
        "removed_chunks": len(obsolete_ids),
        "remaining_chunks": collection.count(),
    }


def main():
    file_path = UPLOAD_DIR / FILENAME

    return reindex_document(
        file_path=file_path,
        filename=FILENAME,
        student_id=STUDENT_ID,
        doc_type=DOC_TYPE,
    )


if __name__ == "__main__":
    main()
