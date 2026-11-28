
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from diagnostic_engine import analyze_student_performance

from database import get_db
from models import (
    Student,
    Topic,
    QuizSession,
    QuizQuestion,
    QuizAttempt,
    QuizResponse
)
from dependencies import get_current_student
from rag_engine import retrieve_context
from llm_engine import generate_quiz_questions


router = APIRouter(prefix="/quiz", tags=["Diagnostic Quiz"])


# =========================================================
# REQUEST SCHEMAS
# =========================================================

class QuizGenerateRequest(BaseModel):
    topic_id: int = Field(gt=0)
    count: int = Field(default=10, ge=1, le=20)
    difficulty: str = "medium"


class AnswerItem(BaseModel):
    question_id: int = Field(gt=0)
    selected_answer: str


class QuizSubmitRequest(BaseModel):
    session_id: int = Field(gt=0)
    answers: list[AnswerItem]


# =========================================================
# GENERATE QUIZ
# =========================================================

@router.post("/generate")
def generate_quiz(
    request: QuizGenerateRequest,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):

    difficulty = request.difficulty.lower()

    if difficulty not in {"easy", "medium", "hard"}:
        raise HTTPException(
            status_code=400,
            detail="Difficulty must be easy, medium, or hard"
        )

    topic = db.query(Topic).filter(
        Topic.id == request.topic_id,
        Topic.student_id == student.id
    ).first()

    if not topic:
        raise HTTPException(
            status_code=404,
            detail="Topic not found"
        )

    try:
        # Retrieve relevant notes and past papers.
        context_chunks = []

        for doc_type in ["notes", "past_paper"]:
            context_chunks.extend(
                retrieve_context(
                    student_id=student.id,
                    query=topic.name,
                    doc_type=doc_type,
                    top_k=4
                )
            )

        if not context_chunks:
            raise HTTPException(
                status_code=404,
                detail="No relevant study notes or past papers found"
            )

        # Generate questions using Gemini.
        result = generate_quiz_questions(
            topic=topic.name,
            context_chunks=context_chunks,
            count=request.count,
            difficulty=difficulty
        )

        questions = result["questions"]

        # Create a quiz session.
        session = QuizSession(
            student_id=student.id,
            topic_id=topic.id,
            difficulty=difficulty,
            total_questions=len(questions),
            status="pending"
        )

        db.add(session)
        db.flush()

        # Store questions without exposing correct answers.
        response_questions = []

        for item in questions:

            question = QuizQuestion(
                session_id=session.id,
                topic_id=topic.id,
                question=item["question"],
                option_a=item["option_a"],
                option_b=item["option_b"],
                option_c=item["option_c"],
                option_d=item["option_d"],
                correct_answer=item["correct_answer"],
                explanation=item["explanation"],
                difficulty=item["difficulty"]
            )

            db.add(question)
            db.flush()

            response_questions.append({
                "question_id": question.id,
                "question": question.question,
                "options": {
                    "A": question.option_a,
                    "B": question.option_b,
                    "C": question.option_c,
                    "D": question.option_d
                }
            })

        db.commit()

        return {
            "message": "Diagnostic quiz generated successfully",
            "session_id": session.id,
            "topic": topic.name,
            "difficulty": difficulty,
            "total_questions": len(response_questions),
            "questions": response_questions
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Quiz generation failed: {str(error)}"
        )


# =========================================================
# SUBMIT QUIZ
# =========================================================

@router.post("/submit")
def submit_quiz(
    request: QuizSubmitRequest,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):

    session = db.query(QuizSession).filter(
        QuizSession.id == request.session_id,
        QuizSession.student_id == student.id
    ).first()

    if not session:
        raise HTTPException(
            status_code=404,
            detail="Quiz session not found"
        )

    if session.status != "pending":
        raise HTTPException(
            status_code=400,
            detail="This quiz has already been submitted"
        )

    if len(request.answers) != session.total_questions:
        raise HTTPException(
            status_code=400,
            detail="Submit an answer for every question"
        )

    question_ids = [
        answer.question_id for answer in request.answers
    ]

    if len(set(question_ids)) != len(question_ids):
        raise HTTPException(
            status_code=400,
            detail="Duplicate question IDs are not allowed"
        )

    questions = db.query(QuizQuestion).filter(
        QuizQuestion.session_id == session.id
    ).all()

    question_map = {
        question.id: question for question in questions
    }

    if set(question_ids) != set(question_map.keys()):
        raise HTTPException(
            status_code=400,
            detail="Submitted questions do not match this quiz session"
        )

    normalized_answers = {}

    for answer in request.answers:
        selected = answer.selected_answer.strip().upper()

        if selected not in {"A", "B", "C", "D"}:
            raise HTTPException(
                status_code=400,
                detail="Answers must be A, B, C, or D"
            )

        normalized_answers[answer.question_id] = selected

    correct_count = 0
    review = []

    try:
        attempt = QuizAttempt(
            student_id=student.id,
            topic_id=session.topic_id,
            total_questions=session.total_questions,
            correct_answers=0,
            accuracy=0.0
        )

        db.add(attempt)
        db.flush()

        for question_id, selected in normalized_answers.items():

            question = question_map[question_id]

            is_correct = selected == question.correct_answer

            if is_correct:
                correct_count += 1

            db.add(
                QuizResponse(
                    attempt_id=attempt.id,
                    question_id=question.id,
                    selected_answer=selected,
                    is_correct=int(is_correct)
                )
            )

            review.append({
                "question_id": question.id,
                "question": question.question,
                "selected_answer": selected,
                "correct_answer": question.correct_answer,
                "is_correct": is_correct,
                "explanation": question.explanation
            })

        accuracy = round(
            (correct_count / session.total_questions) * 100,
            2
        )

        attempt.correct_answers = correct_count
        attempt.accuracy = accuracy

        session.status = "completed"

        db.commit()
        db.refresh(attempt)

        return {
            "message": "Quiz submitted successfully",
            "attempt_id": attempt.id,
            "session_id": session.id,
            "topic_id": session.topic_id,
            "total_questions": session.total_questions,
            "correct_answers": correct_count,
            "incorrect_answers": (
                session.total_questions - correct_count
            ),
            "accuracy": accuracy,
            "review": review
        }

    except Exception as error:
        db.rollback()

        if isinstance(error, IntegrityError):
            raise HTTPException(
                status_code=500,
                detail="Failed to save quiz results"
            )

        raise HTTPException(
            status_code=500,
            detail=f"Quiz submission failed: {str(error)}"
        )


# =========================================================
# QUIZ HISTORY
# =========================================================

@router.get("/history")
def get_quiz_history(
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):

    attempts = db.query(QuizAttempt).filter(
        QuizAttempt.student_id == student.id
    ).order_by(
        QuizAttempt.attempted_at.desc()
    ).all()

    history = []

    for attempt in attempts:

        topic = db.query(Topic).filter(
            Topic.id == attempt.topic_id
        ).first()

        history.append({
            "attempt_id": attempt.id,
            "topic_id": attempt.topic_id,
            "topic_name": topic.name if topic else None,
            "total_questions": attempt.total_questions,
            "correct_answers": attempt.correct_answers,
            "accuracy": attempt.accuracy,
            "attempted_at": attempt.attempted_at
        })

    return {
        "student_id": student.id,
        "total_attempts": len(history),
        "history": history
    }
# =========================================================
# DIAGNOSTIC ANALYSIS
# =========================================================

@router.get("/analysis")
def get_diagnostic_analysis(
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db)
):
    try:
        analysis = analyze_student_performance(
            db=db,
            student_id=student.id
        )

        return {
            "message": "Diagnostic analysis generated successfully",
            "analysis": analysis
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Diagnostic analysis failed: {str(error)}"
        )