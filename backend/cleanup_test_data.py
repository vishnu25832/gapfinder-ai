from rag_engine import get_student_collection


STUDENT_ID = 1
TEST_FILENAME = "demo_notes.txt"


def cleanup_test_document(collection, filename=TEST_FILENAME):
    """Delete test-document chunks from a supplied collection."""

    collection.delete(
        where={"filename": filename}
    )

    remaining_records = collection.count()

    print("Old demo test document removed.")
    print("Remaining chunks:", remaining_records)

    return remaining_records


def main():
    collection = get_student_collection(STUDENT_ID)

    return cleanup_test_document(collection)


if __name__ == "__main__":
    main()
