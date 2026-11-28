
from pathlib import Path
import chromadb
import hashlib

from embedding_engine import generate_embedding


BASE_DIR = Path(__file__).resolve().parent.parent
VECTOR_DB_PATH = BASE_DIR / "storage" / "chroma_db"

client = chromadb.PersistentClient(
    path=str(VECTOR_DB_PATH)
)


def get_student_collection(student_id: int):
    """Get a separate vector collection for each student."""

    if student_id < 1:
        raise ValueError("Invalid student ID")

    return client.get_or_create_collection(
        name=f"student_{student_id}_materials",
        metadata={"description": "Student study materials"}
    )


def store_chunks(
    student_id: int,
    chunks: list[dict]
):
    """Generate embeddings and store chunks without creating duplicates."""

    if not chunks:
        return 0

    collection = get_student_collection(student_id)

    texts = [chunk["text"] for chunk in chunks]
    embeddings = [generate_embedding(text) for text in texts]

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

    metadatas = [
        {
            **chunk["metadata"],
            "student_id": student_id
        }
        for chunk in chunks
    ]

    collection.upsert(
        ids=ids,
        documents=texts,
        embeddings=embeddings,
        metadatas=metadatas
    )

    return len(texts)

def retrieve_context(
    student_id: int,
    query: str,
    doc_type: str | None = None,
    top_k: int = 4
):
    """Retrieve relevant source chunks without generating an answer."""

    if not query.strip():
        raise ValueError("Query cannot be empty")

    collection = get_student_collection(student_id)

    if collection.count() == 0:
        return []

    query_embedding = generate_embedding(query)

    filters = {"student_id": student_id}

    if doc_type:
        filters = {
            "$and": [
                {"student_id": student_id},
                {"doc_type": doc_type}
            ]
        }

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, collection.count()),
        where=filters,
        include=["documents", "metadatas", "distances"]
    )

    retrieved = []

    for index, content in enumerate(results["documents"][0]):
        metadata = results["metadatas"][0][index]

        retrieved.append({
            "content": content,
            "filename": metadata["filename"],
            "page": metadata["page"],
            "doc_type": metadata["doc_type"],
            "distance": results["distances"][0][index]
        })

    return retrieved

def retrieve_all_syllabus_chunks(student_id: int):
    """Retrieve all syllabus chunks for a student."""

    collection = get_student_collection(student_id)

    if collection.count() == 0:
        return []

    results = collection.get(
        where={"doc_type": "syllabus"},
        include=["documents", "metadatas"]
    )

    retrieved = []

    for index, content in enumerate(results["documents"]):
        metadata = results["metadatas"][index]

        retrieved.append({
            "content": content,
            "filename": metadata["filename"],
            "page": metadata["page"],
            "doc_type": metadata["doc_type"],
            "chunk_index": metadata["chunk_index"]
        })

    retrieved.sort(
        key=lambda item: (
            item["filename"],
            item["page"],
            item["chunk_index"]
        )
    )

    return retrieved
