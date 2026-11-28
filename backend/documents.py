
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from database import get_db
from models import Student, StudyDocument
from dependencies import get_current_student
from ingestion import process_document
from rag_engine import store_chunks, retrieve_context

router = APIRouter(prefix="/documents", tags=["Documents"])

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "storage" / "uploads"

MAX_FILE_SIZE = 10 * 1024 * 1024

ALLOWED_TYPES = {
    "syllabus",
    "notes",
    "past_paper"
}


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    doc_type: str = Form(...),
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    if doc_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Invalid document type"
        )

    original_name = Path(file.filename or "").name
    extension = Path(original_name).suffix.lower()

    if extension not in {".pdf", ".txt"}:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and TXT files are supported"
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty"
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Maximum upload size is 10 MB"
        )

    student_dir = UPLOAD_DIR / f"student_{student.id}"
    student_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid4().hex}{extension}"
    file_path = student_dir / stored_name

    try:
        file_path.write_bytes(content)

        chunks = process_document(
            str(file_path),
            original_name,
            doc_type
        )

        if not chunks:
            raise HTTPException(
                status_code=422,
                detail="No readable text found in document"
            )

        stored_count = store_chunks(
            student_id=student.id,
            chunks=chunks
        )

        document = StudyDocument(
            student_id=student.id,
            filename=original_name,
            doc_type=doc_type
        )

        db.add(document)
        db.commit()
        db.refresh(document)

        return {
            "message": "Document uploaded and indexed successfully",
            "document_id": document.id,
            "filename": original_name,
            "document_type": doc_type,
            "chunks_created": len(chunks),
            "chunks_stored": stored_count
        }

    except HTTPException:
        file_path.unlink(missing_ok=True)
        raise

    except Exception as error:
        db.rollback()
        file_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=500,
            detail=f"Document processing failed: {str(error)}"
        )


@router.get("/search")
def search_documents(
    query: str,
    doc_type: str | None = None,
    top_k: int = 4,
    student: Student = Depends(get_current_student)
):
    if doc_type and doc_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Invalid document type"
        )

    if not 1 <= top_k <= 10:
        raise HTTPException(
            status_code=400,
            detail="top_k must be between 1 and 10"
        )

    try:
        results = retrieve_context(
            student_id=student.id,
            query=query,
            doc_type=doc_type,
            top_k=top_k
        )

        return {
            "query": query,
            "results_count": len(results),
            "results": results
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Document retrieval failed"
        )
