
from pathlib import Path

from ingestion import process_document
from rag_engine import store_chunks, retrieve_context


# Create sample study material
project_dir = Path(__file__).resolve().parent.parent
upload_dir = project_dir / "storage" / "uploads"
upload_dir.mkdir(parents=True, exist_ok=True)

sample_file = upload_dir / "demo_notes.txt"

sample_file.write_text(
    """
    Database Management Systems

    A database is an organized collection of data.
    A DBMS is software used to create, manage and
    retrieve data from databases.

    Normalization is the process of organizing
    database tables to reduce data redundancy
    and improve data integrity.

    First Normal Form requires each table cell
    to contain a single atomic value.
    """,
    encoding="utf-8"
)

# Extract and chunk
chunks = process_document(
    str(sample_file),
    "demo_notes.txt",
    "notes"
)

print("Extracted chunks:", len(chunks))

# Generate embeddings and store
stored = store_chunks(
    student_id=1,
    chunks=chunks
)

print("Stored chunks:", stored)

# Retrieve relevant context
results = retrieve_context(
    student_id=1,
    query="What is database normalization?",
    doc_type="notes",
    top_k=3
)

print("\nRetrieved results:")

for result in results:
    print("\nSource:", result["filename"])
    print("Page:", result["page"])
    print("Content:", result["content"])
    print("Distance:", result["distance"])
