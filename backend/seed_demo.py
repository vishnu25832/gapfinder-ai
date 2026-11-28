import hashlib
import secrets

from database import Base, engine, SessionLocal
from models import Student


def hash_password(password):
    salt = secrets.token_hex(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        200000
    ).hex()

    return f"{salt}${password_hash}"


def seed_demo_user():
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    try:
        existing = db.query(Student).filter_by(
            username="demo"
        ).first()

        if existing:
            print("Demo account already exists!")
            return

        student = Student(
            username="demo",
            password_hash=hash_password("demo123")
        )

        db.add(student)
        db.commit()

        print("Demo account created successfully!")

    finally:
        db.close()


if __name__ == "__main__":
    seed_demo_user()
