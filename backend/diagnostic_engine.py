
from sqlalchemy.orm import Session

from models import (
    Topic,
    QuizAttempt,
    QuizResponse,
    QuizQuestion
)

from rag_engine import retrieve_context


# =========================================================
# PROFICIENCY CLASSIFICATION
# =========================================================

def classify_proficiency(accuracy: float) -> str:

    if accuracy < 40:
        return "Beginner"

    if accuracy < 70:
        return "Developing"

    if accuracy < 85:
        return "Proficient"

    return "Strong"


# =========================================================
# RECOMMENDED QUIZ DIFFICULTY
# =========================================================

def recommend_difficulty(accuracy: float) -> str:

    if accuracy < 40:
        return "easy"

    if accuracy < 70:
        return "medium"

    if accuracy < 85:
        return "medium"

    return "hard"


# =========================================================
# STUDENT PERFORMANCE ANALYSIS
# =========================================================

def analyze_student_performance(
    db: Session,
    student_id: int
) -> dict:

    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.student_id == student_id)
        .order_by(QuizAttempt.attempted_at.asc())
        .all()
    )

    if not attempts:
        return {
            "student_id": student_id,
            "total_attempts": 0,
            "total_questions": 0,
            "correct_answers": 0,
            "overall_accuracy": 0,
            "proficiency": "Not Assessed",
            "topic_performance": [],
            "difficulty_analysis": {},
            "weak_topics": [],
            "recommendations": [],
            "progress": {
                "trend": "No data",
                "change": 0,
                "topic_progress": []
            }
        }

    # =====================================================
    # OVERALL PERFORMANCE
    # =====================================================

    total_questions = sum(
        attempt.total_questions for attempt in attempts
    )

    total_correct = sum(
        attempt.correct_answers for attempt in attempts
    )

    overall_accuracy = round(
        (total_correct / total_questions) * 100, 2
    ) if total_questions else 0

    # =====================================================
    # TOPIC-WISE PERFORMANCE
    # =====================================================

    topic_performance = []

    topics = (
        db.query(Topic)
        .filter(Topic.student_id == student_id)
        .all()
    )

    for topic in topics:

        topic_attempts = [
            attempt for attempt in attempts
            if attempt.topic_id == topic.id
        ]

        if not topic_attempts:
            continue

        topic_questions = sum(
            attempt.total_questions
            for attempt in topic_attempts
        )

        topic_correct = sum(
            attempt.correct_answers
            for attempt in topic_attempts
        )

        accuracy = round(
            (topic_correct / topic_questions) * 100, 2
        ) if topic_questions else 0

        topic_performance.append({
            "topic_id": topic.id,
            "topic_name": topic.name,
            "total_attempts": len(topic_attempts),
            "total_questions": topic_questions,
            "correct_answers": topic_correct,
            "accuracy": accuracy,
            "proficiency": classify_proficiency(accuracy)
        })

    topic_performance.sort(
        key=lambda item: item["accuracy"]
    )

    # =====================================================
    # DIFFICULTY-WISE PERFORMANCE
    # =====================================================

    difficulty_analysis = {}

    responses = (
        db.query(
            QuizQuestion.difficulty,
            QuizResponse.is_correct
        )
        .join(
            QuizResponse,
            QuizResponse.question_id == QuizQuestion.id
        )
        .join(
            QuizAttempt,
            QuizAttempt.id == QuizResponse.attempt_id
        )
        .filter(
            QuizAttempt.student_id == student_id
        )
        .all()
    )

    difficulty_stats = {}

    for difficulty, is_correct in responses:

        difficulty = difficulty or "unknown"

        if difficulty not in difficulty_stats:
            difficulty_stats[difficulty] = {
                "total": 0,
                "correct": 0
            }

        difficulty_stats[difficulty]["total"] += 1
        difficulty_stats[difficulty]["correct"] += int(
            bool(is_correct)
        )

    for difficulty, stats in difficulty_stats.items():

        accuracy = round(
            (stats["correct"] / stats["total"]) * 100, 2
        ) if stats["total"] else 0

        difficulty_analysis[difficulty] = {
            "total_questions": stats["total"],
            "correct_answers": stats["correct"],
            "accuracy": accuracy
        }

    # =====================================================
    # WEAK TOPICS
    # =====================================================

    weak_topics = [
        topic for topic in topic_performance
        if topic["accuracy"] < 70
    ]

    # =====================================================
    # PERSONALIZED RECOMMENDATIONS
    # =====================================================

    recommendations = []

    for topic in topic_performance:

        accuracy = topic["accuracy"]

        if accuracy < 40:
            priority = "high"
            action = (
                "Revisit the fundamentals and study the "
                "relevant notes before attempting another quiz."
            )

        elif accuracy < 70:
            priority = "medium"
            action = (
                "Revise the topic and practise additional "
                "questions to improve understanding."
            )

        elif accuracy < 85:
            priority = "low"
            action = (
                "Practise application-based questions "
                "to improve consistency."
            )

        else:
            priority = "low"
            action = (
                "Continue practising with more challenging "
                "questions."
            )

        # Retrieve relevant notes for this topic.
        try:
            note_results = retrieve_context(
                student_id=student_id,
                query=topic["topic_name"],
                doc_type="notes",
                top_k=3
            )

            study_materials = [
                {
                    "filename": item["filename"],
                    "page": item["page"],
                    "content": item["content"],
                    "distance": item["distance"]
                }
                for item in note_results
            ]

        except Exception:
            study_materials = []

        recommendations.append({
            "topic_id": topic["topic_id"],
            "topic_name": topic["topic_name"],
            "accuracy": accuracy,
            "priority": priority,
            "action": action,
            "recommended_difficulty": recommend_difficulty(
                accuracy
            ),
            "study_materials": study_materials
        })

    recommendations.sort(
        key=lambda item: {
            "high": 0,
            "medium": 1,
            "low": 2
        }[item["priority"]]
    )

    # =====================================================
    # TOPIC-WISE PROGRESS TRACKING
    # =====================================================

    topic_progress = []

    for topic in topic_performance:

        topic_attempts = [
            attempt for attempt in attempts
            if attempt.topic_id == topic["topic_id"]
        ]

        if len(topic_attempts) < 2:

            topic_progress.append({
                "topic_id": topic["topic_id"],
                "topic_name": topic["topic_name"],
                "trend": "Insufficient data",
                "change": 0,
                "attempts_compared": len(topic_attempts)
            })

            continue

        previous_accuracy = topic_attempts[-2].accuracy
        latest_accuracy = topic_attempts[-1].accuracy

        change = round(
            latest_accuracy - previous_accuracy, 2
        )

        if change > 0:
            trend = "Improving"
        elif change < 0:
            trend = "Declining"
        else:
            trend = "Stable"

        topic_progress.append({
            "topic_id": topic["topic_id"],
            "topic_name": topic["topic_name"],
            "trend": trend,
            "change": change,
            "attempts_compared": 2
        })

    comparable_progress = [
        item for item in topic_progress
        if item["trend"] != "Insufficient data"
    ]

    if not comparable_progress:

        overall_trend = "Insufficient data"
        overall_change = 0

    else:

        overall_change = round(
            sum(
                item["change"]
                for item in comparable_progress
            ) / len(comparable_progress),
            2
        )

        if overall_change > 0:
            overall_trend = "Improving"
        elif overall_change < 0:
            overall_trend = "Declining"
        else:
            overall_trend = "Stable"

    # =====================================================
    # FINAL PROFICIENCY
    # =====================================================

    proficiency = classify_proficiency(overall_accuracy)

    if len(attempts) < 2:
        proficiency = f"{proficiency} (Provisional)"

    # =====================================================
    # FINAL RESPONSE
    # =====================================================

    return {
        "student_id": student_id,
        "total_attempts": len(attempts),
        "total_questions": total_questions,
        "correct_answers": total_correct,
        "overall_accuracy": overall_accuracy,
        "proficiency": proficiency,
        "topic_performance": topic_performance,
        "difficulty_analysis": difficulty_analysis,
        "weak_topics": weak_topics,
        "recommendations": recommendations,
        "progress": {
            "trend": overall_trend,
            "change": overall_change,
            "topic_progress": topic_progress
        }
    }
