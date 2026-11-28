
from collections import defaultdict

from rag_engine import get_student_collection


STUDENT_ID = 1


def deduplicate_collection(collection):
    """Remove duplicate chunks from a supplied ChromaDB collection."""

    data = collection.get(
        include=["documents", "metadatas"]
    )

    groups = defaultdict(list)

    for record_id, document, metadata in zip(
        data["ids"],
        data["documents"],
        data["metadatas"],
    ):
        key = (
            metadata.get("student_id"),
            metadata.get("doc_type"),
            metadata.get("filename"),
            metadata.get("page"),
            metadata.get("chunk_index"),
            document,
        )

        groups[key].append(record_id)

    duplicate_ids = []

    for record_ids in groups.values():
        duplicate_ids.extend(record_ids[1:])

    print("Total records:", len(data["ids"]))
    print("Unique records:", len(groups))
    print("Records to remove:", len(duplicate_ids))

    if duplicate_ids:
        collection.delete(ids=duplicate_ids)

    remaining_records = collection.count()

    print("Deduplication completed.")
    print("Remaining records:", remaining_records)

    return {
        "total_records": len(data["ids"]),
        "unique_records": len(groups),
        "removed_records": len(duplicate_ids),
        "remaining_records": remaining_records,
    }


def main():
    collection = get_student_collection(STUDENT_ID)

    return deduplicate_collection(collection)


if __name__ == "__main__":
    main()
