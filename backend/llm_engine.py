
import json

from google.genai import types
from embedding_engine import client


MODEL_NAME = "gemini-2.5-flash"


# =========================================================
# TOPIC GENERATION SCHEMA
# =========================================================

TOPIC_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "subject": {
            "type": "STRING"
        },
        "topics": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "name": {
                        "type": "STRING"
                    },
                    "description": {
                        "type": "STRING"
                    },
                    "source_ids": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"}
                    },
                    "subtopics": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "name": {
                                    "type": "STRING"
                                },
                                "description": {
                                    "type": "STRING"
                                },
                                "source_ids": {
                                    "type": "ARRAY",
                                    "items": {"type": "STRING"}
                                }
                            },
                            "required": [
                                "name",
                                "description",
                                "source_ids"
                            ]
                        }
                    }
                },
                "required": [
                    "name",
                    "description",
                    "source_ids",
                    "subtopics"
                ]
            }
        }
    },
    "required": ["subject", "topics"]
}


# =========================================================
# DIAGNOSTIC QUIZ GENERATION SCHEMA
# =========================================================

QUIZ_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "questions": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "question": {
                        "type": "STRING"
                    },
                    "option_a": {
                        "type": "STRING"
                    },
                    "option_b": {
                        "type": "STRING"
                    },
                    "option_c": {
                        "type": "STRING"
                    },
                    "option_d": {
                        "type": "STRING"
                    },
                    "correct_answer": {
                        "type": "STRING",
                        "enum": ["A", "B", "C", "D"]
                    },
                    "explanation": {
                        "type": "STRING"
                    },
                    "difficulty": {
                        "type": "STRING",
                        "enum": ["easy", "medium", "hard"]
                    }
                },
                "required": [
                    "question",
                    "option_a",
                    "option_b",
                    "option_c",
                    "option_d",
                    "correct_answer",
                    "explanation",
                    "difficulty"
                ]
            }
        }
    },
    "required": ["questions"]
}


# =========================================================
# TOPIC MAP GENERATION
# =========================================================

def generate_topic_map(retrieved_chunks: list[dict]) -> dict:
    """
    Generate a concise hierarchical syllabus topic map
    using only the supplied source passages.

    Duplicate topics and subtopics are merged while
    preserving their source references.
    """

    if not retrieved_chunks:
        raise ValueError("No syllabus context provided")

    context_blocks = []
    valid_source_ids = set()

    for index, chunk in enumerate(retrieved_chunks, start=1):

        source_id = f"SOURCE_{index}"
        valid_source_ids.add(source_id)

        context_blocks.append(
            f"""
[{source_id}]
Filename: {chunk['filename']}
Page: {chunk['page']}

Content:
{chunk['content']}
"""
        )

    context = "\n\n".join(context_blocks)

    prompt = f"""
You are an expert academic syllabus analyst.

Create a concise, well-organized hierarchical topic map
from the supplied syllabus passages.

STRICT RULES:

1. Use ONLY the supplied source passages.
2. Do not use outside knowledge.
3. Do not invent topics or subtopics.
4. Preserve the terminology used in the source material.
5. Identify major syllabus units as top-level topics.
6. Group related concepts under the appropriate parent topic.
7. Aim for 3 to 8 major topics, depending on the actual
   structure and size of the supplied syllabus.
8. Create approximately 2 to 5 meaningful subtopics
   under each major topic when supported by the material.
9. Do not create a separate subtopic for every sentence,
   definition, example, keyword, or minor detail.
10. Combine closely related concepts into one subtopic.
11. Do not repeat the same topic or subtopic using
    slightly different names.
12. Do not create artificial topics just to reach a target count.
13. Do not split a single coherent syllabus unit into
    multiple top-level topics.
14. Every topic must have at least one valid source ID.
15. Every subtopic must have at least one valid source ID.
16. Use only the SOURCE IDs provided below.
17. If the subject cannot be identified, use "Unknown Subject".
18. Keep descriptions short and specific.
19. Do not treat examples or incidental references as
    independent syllabus topics.

IMPORTANT:

Prioritize the actual syllabus structure over the number
of extracted concepts.

A concise and accurate topic map is better than an
excessively detailed list.

Return the result using the required JSON schema.

SOURCE MATERIAL:

{context}
"""

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=TOPIC_SCHEMA,
            temperature=0.1
        )
    )

    if not response.text:
        raise RuntimeError("Gemini returned an empty response")

    try:
        result = json.loads(response.text)
    except json.JSONDecodeError as error:
        raise RuntimeError(
            "Gemini returned invalid JSON"
        ) from error

    # Validate the response structure.
    if not isinstance(result, dict):
        raise ValueError("Invalid topic map response")

    if not result.get("subject"):
        result["subject"] = "Unknown Subject"

    if not isinstance(result.get("topics"), list):
        raise ValueError("Invalid topics structure")

    # Merge duplicate topics and subtopics.
    normalized_topics = []
    topic_lookup = {}

    for topic in result["topics"]:

        topic_name = topic.get("name", "").strip()

        if not topic_name:
            continue

        topic_sources = set(topic.get("source_ids", []))

        if not topic_sources:
            raise ValueError(
                f"Topic has no source citations: {topic_name}"
            )

        if not topic_sources.issubset(valid_source_ids):
            raise ValueError(
                f"Invalid source reference in topic: {topic_name}"
            )

        topic_key = topic_name.casefold()

        if topic_key not in topic_lookup:

            normalized_topic = {
                "name": topic_name,
                "description": topic.get("description", "").strip(),
                "source_ids": sorted(topic_sources),
                "subtopics": []
            }

            topic_lookup[topic_key] = normalized_topic
            normalized_topics.append(normalized_topic)

        else:

            normalized_topic = topic_lookup[topic_key]

            normalized_topic["source_ids"] = sorted(
                set(normalized_topic["source_ids"]) | topic_sources
            )

        # Merge duplicate subtopics under this parent.
        subtopic_lookup = {
            item["name"].casefold(): item
            for item in normalized_topic["subtopics"]
        }

        for subtopic in topic.get("subtopics", []):

            subtopic_name = subtopic.get("name", "").strip()

            if not subtopic_name:
                continue

            subtopic_sources = set(subtopic.get("source_ids", []))

            if not subtopic_sources:
                raise ValueError(
                    f"Subtopic has no source citations: {subtopic_name}"
                )

            if not subtopic_sources.issubset(valid_source_ids):
                raise ValueError(
                    f"Invalid source reference in subtopic: {subtopic_name}"
                )

            subtopic_key = subtopic_name.casefold()

            if subtopic_key not in subtopic_lookup:

                normalized_subtopic = {
                    "name": subtopic_name,
                    "description": subtopic.get("description", "").strip(),
                    "source_ids": sorted(subtopic_sources)
                }

                normalized_topic["subtopics"].append(
                    normalized_subtopic
                )

                subtopic_lookup[subtopic_key] = normalized_subtopic

            else:

                existing_subtopic = subtopic_lookup[subtopic_key]

                existing_subtopic["source_ids"] = sorted(
                    set(existing_subtopic["source_ids"])
                    | subtopic_sources
                )

    if not normalized_topics:
        raise ValueError("No valid syllabus topics were generated.")

    result["topics"] = normalized_topics

    return result


# =========================================================
# DIAGNOSTIC QUIZ GENERATION
# =========================================================

def generate_quiz_questions(
    topic: str,
    context_chunks: list[dict],
    count: int = 10,
    difficulty: str = "medium"
) -> dict:
    """
    Generate diagnostic multiple-choice questions
    grounded in the student's uploaded study materials.

    Each question contains four options, one correct answer,
    an explanation, and a difficulty level.
    """

    if not topic or not topic.strip():
        raise ValueError("Topic cannot be empty")

    if not context_chunks:
        raise ValueError("No study material found for this topic")

    if count < 1 or count > 20:
        raise ValueError("Question count must be between 1 and 20")

    allowed_difficulties = {"easy", "medium", "hard"}

    if difficulty not in allowed_difficulties:
        raise ValueError(
            "Difficulty must be easy, medium, or hard"
        )

    context_blocks = []

    for index, chunk in enumerate(context_chunks, start=1):

        context_blocks.append(
            f"""
[SOURCE_{index}]
Filename: {chunk.get('filename', 'Unknown')}
Page: {chunk.get('page', 'Unknown')}

Content:
{chunk.get('content', '')}
"""
        )

    context = "\n\n".join(context_blocks)

    prompt = f"""
You are an expert diagnostic assessment generator.

Generate exactly {count} multiple-choice questions
for the following topic:

TOPIC: {topic}

DIFFICULTY: {difficulty}

Use the supplied study material as the only factual source.

STRICT RULES:

1. Generate exactly {count} questions.
2. Every question must be relevant to the requested topic.
3. Use ONLY the supplied study material.
4. Do not introduce facts absent from the material.
5. Each question must have exactly four options.
6. Only one option must be correct.
7. Avoid ambiguous or misleading questions.
8. Do not repeat questions.
9. Include a clear explanation for every correct answer.
10. Match the requested difficulty level.
11. Questions should test understanding, not just memorization.
12. Do not reveal answers outside the required JSON structure.

Return the questions using the required JSON schema.

STUDY MATERIAL:

{context}
"""

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=QUIZ_SCHEMA,
            temperature=0.3
        )
    )

    if not response.text:
        raise RuntimeError(
            "Gemini returned an empty quiz response"
        )

    try:
        result = json.loads(response.text)
    except json.JSONDecodeError as error:
        raise RuntimeError(
            "Gemini returned invalid quiz JSON"
        ) from error

    questions = result.get("questions", [])

    if len(questions) != count:
        raise ValueError(
            f"Expected {count} questions, received {len(questions)}"
        )

    valid_answers = {"A", "B", "C", "D"}

    for question in questions:

        if question.get("correct_answer") not in valid_answers:
            raise ValueError("Invalid correct answer")

        for field in [
            "question",
            "option_a",
            "option_b",
            "option_c",
            "option_d",
            "explanation"
        ]:
            if not question.get(field):
                raise ValueError(
                    f"Generated question is missing {field}"
                )

        if question.get("difficulty") not in allowed_difficulties:
            raise ValueError("Invalid question difficulty")

    return result
