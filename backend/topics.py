from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Student, Topic, TopicSource
from dependencies import get_current_student
from topic_mapper import generate_and_save_topic_map

router = APIRouter(prefix="/topics", tags=["Topics"])


@router.post("/generate")
def generate_topics(
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    try:
        result = generate_and_save_topic_map(
            student_id=student.id,
            db=db
        )

        return {
            "message": "Topic map generated successfully",
            "student_id": student.id,
            "topic_map": result
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Topic generation failed: {str(error)}"
        )


@router.get("/")
def get_topics(
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    topics = db.query(Topic).filter(
        Topic.student_id == student.id
    ).all()

    result = []

    for topic in topics:
        sources = db.query(TopicSource).filter(
            TopicSource.topic_id == topic.id
        ).all()

        result.append({
            "id": topic.id,
            "name": topic.name,
            "parent_topic": topic.parent_topic,
            "exam_frequency": topic.exam_frequency,
            "sources": [
                {
                    "filename": source.filename,
                    "page": source.page,
                    "chunk_index": source.chunk_index
                }
                for source in sources
            ]
        })

    return {
        "student_id": student.id,
        "total_topics": len(result),
        "topics": result
    }
