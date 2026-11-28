
from database import SessionLocal
from models import Topic, TopicSource, QuizAttempt


STUDENT_ID = 1

# Duplicate topic ID -> original topic ID
MERGE_MAP = {
    51: 22,
    52: 23,
    53: 24,
    54: 25,
    55: 26,
    56: 27,
    57: 28,
    58: 29,
    59: 30,
    60: 31,
    61: 32,
    62: 33,
    63: 34,
    64: 35,
    65: 36,
}


def merge_duplicate_topics(
    db,
    merge_map=MERGE_MAP,
    student_id=STUDENT_ID,
):
    """Merge duplicate topics and preserve attempts and citations."""

    try:
        for duplicate_id, original_id in merge_map.items():

            if duplicate_id == original_id:
                raise ValueError(
                    f"Duplicate and original topic IDs cannot be the same: "
                    f"{duplicate_id}"
                )

            duplicate = (
                db.query(Topic)
                .filter(
                    Topic.id == duplicate_id,
                    Topic.student_id == student_id,
                )
                .first()
            )

            original = (
                db.query(Topic)
                .filter(
                    Topic.id == original_id,
                    Topic.student_id == student_id,
                )
                .first()
            )

            if duplicate is None or original is None:
                raise ValueError(
                    f"Missing topic: {duplicate_id} or {original_id}"
                )

            # Reassign only this student's quiz attempts.
            (
                db.query(QuizAttempt)
                .filter(
                    QuizAttempt.topic_id == duplicate_id,
                    QuizAttempt.student_id == student_id,
                )
                .update(
                    {QuizAttempt.topic_id: original_id},
                    synchronize_session=False,
                )
            )

            # Existing citations on the original topic.
            existing_sources = {
                (
                    source.filename,
                    source.page,
                    source.chunk_index,
                )
                for source in (
                    db.query(TopicSource)
                    .filter(TopicSource.topic_id == original_id)
                    .all()
                )
            }

            # Load duplicate citations and preserve their data.
            duplicate_sources = (
                db.query(TopicSource)
                .filter(TopicSource.topic_id == duplicate_id)
                .all()
            )

            new_sources = []

            for source in duplicate_sources:
                source_key = (
                    source.filename,
                    source.page,
                    source.chunk_index,
                )

                if source_key not in existing_sources:
                    new_sources.append(source_key)
                    existing_sources.add(source_key)

                # Delete the original duplicate citation object.
                db.delete(source)

            # Flush deletions before inserting replacement citations.
            db.flush()

            for filename, page, chunk_index in new_sources:
                db.add(
                    TopicSource(
                        topic_id=original_id,
                        filename=filename,
                        page=page,
                        chunk_index=chunk_index,
                    )
                )

            # Remove the duplicate topic.
            db.delete(duplicate)

        # Commit all topic merges together.
        db.commit()

        remaining_topics = (
            db.query(Topic)
            .filter(Topic.student_id == student_id)
            .count()
        )

        result = {
            "merged_topics": len(merge_map),
            "remaining_topics": remaining_topics,
            "student_id": student_id,
        }

        print("Topic migration completed.")
        print("Merged topics:", result["merged_topics"])
        print("Remaining topics:", remaining_topics)

        return result

    except Exception:
        db.rollback()
        raise


def main():
    db = SessionLocal()

    try:
        return merge_duplicate_topics(
            db=db,
            merge_map=MERGE_MAP,
            student_id=STUDENT_ID,
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
