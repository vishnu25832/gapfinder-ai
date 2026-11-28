
from sqlalchemy.orm import Session

from models import Topic, TopicSource
from rag_engine import get_student_collection
from llm_engine import generate_topic_map


def retrieve_all_syllabus_chunks(student_id: int) -> list[dict]:
    """Retrieve unique syllabus chunks for one student."""

    collection = get_student_collection(student_id)

    if collection.count() == 0:
        return []

    results = collection.get(
        where={
            "$and": [
                {"student_id": student_id},
                {"doc_type": "syllabus"}
            ]
        },
        include=["documents", "metadatas"]
    )

    chunks = []
    seen = set()

    for content, metadata in zip(
        results["documents"],
        results["metadatas"]
    ):
        key = (
            metadata["filename"],
            metadata["page"],
            metadata.get("chunk_index", 0),
            content
        )

        if key in seen:
            continue

        seen.add(key)

        chunks.append({
            "content": content,
            "filename": metadata["filename"],
            "page": metadata["page"],
            "chunk_index": metadata.get("chunk_index", 0)
        })

    chunks.sort(
        key=lambda item: (
            item["filename"],
            item["page"],
            item["chunk_index"]
        )
    )

    return chunks


def save_topic_map(
    student_id: int,
    topic_map: dict,
    source_chunks: list[dict],
    db: Session
):
    """Save topics and citations without creating duplicates."""

    source_lookup = {
        f"SOURCE_{index}": chunk
        for index, chunk in enumerate(source_chunks, start=1)
    }

    # Cache existing topics using case-insensitive keys.
    existing_topics = db.query(Topic).filter(
        Topic.student_id == student_id
    ).order_by(Topic.id).all()

    topic_lookup = {}

    for topic in existing_topics:
        key = (
            topic.name.strip().casefold(),
            topic.parent_topic.strip().casefold()
            if topic.parent_topic else None
        )

        # Keep the first existing record if duplicates are encountered.
        topic_lookup.setdefault(key, topic)

    def find_or_create_topic(name: str, parent_name: str | None):
        name = name.strip()

        key = (
            name.casefold(),
            parent_name.strip().casefold()
            if parent_name else None
        )

        topic = topic_lookup.get(key)

        if topic:
            return topic

        topic = Topic(
            student_id=student_id,
            name=name,
            parent_topic=parent_name,
            exam_frequency=0
        )

        db.add(topic)
        db.flush()

        topic_lookup[key] = topic

        return topic

    def replace_sources(topic_id: int, source_ids: list[str]):
        """Replace citations while preventing duplicate references."""

        db.query(TopicSource).filter(
            TopicSource.topic_id == topic_id
        ).delete(synchronize_session=False)

        unique_sources = {}

        for source_id in source_ids:
            source = source_lookup[source_id]

            key = (
                source["filename"],
                source["page"],
                source["chunk_index"]
            )

            unique_sources[key] = source

        for source in unique_sources.values():
            db.add(
                TopicSource(
                    topic_id=topic_id,
                    filename=source["filename"],
                    page=source["page"],
                    chunk_index=source["chunk_index"]
                )
            )

    saved_topics = []

    try:
        for topic_data in topic_map["topics"]:

            topic_name = topic_data["name"].strip()

            if not topic_name:
                continue

            parent_topic = find_or_create_topic(
                topic_name,
                None
            )

            replace_sources(
                parent_topic.id,
                topic_data["source_ids"]
            )

            saved_parent = {
                "id": parent_topic.id,
                "name": parent_topic.name,
                "parent_topic": None,
                "subtopics": []
            }

            for subtopic_data in topic_data.get("subtopics", []):

                subtopic_name = subtopic_data["name"].strip()

                if not subtopic_name:
                    continue

                child_topic = find_or_create_topic(
                    subtopic_name,
                    parent_topic.name
                )

                # Keep the canonical parent name.
                child_topic.parent_topic = parent_topic.name

                replace_sources(
                    child_topic.id,
                    subtopic_data["source_ids"]
                )

                saved_parent["subtopics"].append({
                    "id": child_topic.id,
                    "name": child_topic.name,
                    "parent_topic": parent_topic.name
                })

            saved_topics.append(saved_parent)

        db.commit()

        return {
            "subject": topic_map["subject"],
            "total_topics": len(saved_topics),
            "total_subtopics": sum(
                len(topic["subtopics"])
                for topic in saved_topics
            ),
            "topics": saved_topics
        }

    except Exception:
        db.rollback()
        raise


def generate_and_save_topic_map(
    student_id: int,
    db: Session
):
    """Generate, validate and save a grounded syllabus topic map."""

    chunks = retrieve_all_syllabus_chunks(student_id)

    if not chunks:
        raise ValueError(
            "No syllabus documents found. Upload a syllabus first."
        )

    topic_map = generate_topic_map(chunks)

    if not topic_map.get("topics"):
        raise ValueError(
            "No syllabus topics could be extracted."
        )

    valid_source_ids = {
        f"SOURCE_{index}"
        for index in range(1, len(chunks) + 1)
    }

    for topic in topic_map["topics"]:

        if not topic.get("source_ids"):
            raise ValueError(
                f"Topic has no source citations: {topic.get('name')}"
            )

        for source_id in topic["source_ids"]:
            if source_id not in valid_source_ids:
                raise ValueError(
                    f"Invalid source reference: {source_id}"
                )

        for subtopic in topic.get("subtopics", []):

            if not subtopic.get("source_ids"):
                raise ValueError(
                    f"Subtopic has no source citations: "
                    f"{subtopic.get('name')}"
                )

            for source_id in subtopic["source_ids"]:
                if source_id not in valid_source_ids:
                    raise ValueError(
                        f"Invalid source reference: {source_id}"
                    )

    return save_topic_map(
        student_id=student_id,
        topic_map=topic_map,
        source_chunks=chunks,
        db=db
    )

