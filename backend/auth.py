import hashlib
import secrets

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import get_db
from models import Student, UserSession

router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    username: str
    password: str


def verify_password(password, stored_hash):
    try:
        salt, original_hash = stored_hash.split("$")

        calculated_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode(),
            salt.encode(),
            200000
        ).hex()

        return secrets.compare_digest(
            calculated_hash,
            original_hash
        )

    except ValueError:
        return False


@router.post("/login")
def login(
    credentials: LoginRequest,
    db: Session = Depends(get_db)
):
    student = db.query(Student).filter(
        Student.username == credentials.username
    ).first()

    if not student or not verify_password(
        credentials.password,
        student.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    token = secrets.token_urlsafe(32)

    session = UserSession(
        student_id=student.id,
        token=token
    )

    db.add(session)
    db.commit()

    return {
        "message": "Login successful",
        "student_id": student.id,
        "username": student.username,
        "access_token": token,
        "token_type": "bearer"
    }
