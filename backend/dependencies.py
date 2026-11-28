
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from database import get_db
from models import UserSession, Student

security = HTTPBearer()


def get_current_student(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    session = db.query(UserSession).filter(
        UserSession.token == credentials.credentials
    ).first()

    if not session:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired session"
        )

    student = db.query(Student).filter(
        Student.id == session.student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=401,
            detail="Student account not found"
        )

    return student
