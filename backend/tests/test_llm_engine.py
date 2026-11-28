
import json
from types import SimpleNamespace

import pytest

import llm_engine


def syllabus_chunks():
    return [
        {
            "filename": "dbms.pdf",
            "page": 1,
            "content": "A database stores organized information.",
        },
        {
            "filename": "dbms.pdf",
            "page": 2,
            "content": "A DBMS manages database operations.",
        },
    ]


def valid_topic_response():
    return {
        "subject": "DBMS",
        "topics": [
            {
                "name": "Database Fundamentals",
                "description": "Basic database concepts",
                "source_ids": ["SOURCE_1"],
                "subtopics": [
                    {
                        "name": "Database Concepts",
                        "description": "Introduction to databases",
                        "source_ids": ["SOURCE_1"],
                    }
                ],
            }
        ],
    }


def valid_question():
    return {
        "question": "What is a DBMS?",
        "option_a": "Database management system",
        "option_b": "Programming language",
        "option_c": "Operating system",
        "option_d": "Network protocol",
        "correct_answer": "A",
        "explanation": "A DBMS manages databases.",
        "difficulty": "medium",
    }


def valid_quiz_response():
    return {
        "questions": [valid_question(), valid_question()]
    }


def mock_gemini(monkeypatch, response_text):
    captured = {}

    def fake_generate_content(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(text=response_text)

    fake_client = SimpleNamespace(
        models=SimpleNamespace(
            generate_content=fake_generate_content
        )
    )

    monkeypatch.setattr(llm_engine, "client", fake_client)

    return captured


# =====================================================
# TOPIC MAP GENERATION TESTS
# =====================================================

def test_generate_topic_map_rejects_empty_chunks():
    with pytest.raises(
        ValueError,
        match="No syllabus context provided",
    ):
        llm_engine.generate_topic_map([])


def test_generate_topic_map_calls_gemini(monkeypatch):
    response = valid_topic_response()

    captured = mock_gemini(
        monkeypatch,
        json.dumps(response),
    )

    result = llm_engine.generate_topic_map(syllabus_chunks())

    assert result["subject"] == "DBMS"
    assert len(result["topics"]) == 1

    assert captured["model"] == llm_engine.MODEL_NAME
    assert "SOURCE_1" in captured["contents"]
    assert "SOURCE_2" in captured["contents"]


def test_generate_topic_map_uses_required_json_configuration(
    monkeypatch,
):
    captured = mock_gemini(
        monkeypatch,
        json.dumps(valid_topic_response()),
    )

    llm_engine.generate_topic_map(syllabus_chunks())

    config = captured["config"]

    assert config.response_mime_type == "application/json"
    assert config.response_schema == llm_engine.TOPIC_SCHEMA
    assert config.temperature == 0.1


def test_generate_topic_map_rejects_empty_response(monkeypatch):
    mock_gemini(monkeypatch, None)

    with pytest.raises(
        RuntimeError,
        match="Gemini returned an empty response",
    ):
        llm_engine.generate_topic_map(syllabus_chunks())


def test_generate_topic_map_rejects_invalid_json(monkeypatch):
    mock_gemini(monkeypatch, "{invalid json")

    with pytest.raises(
        RuntimeError,
        match="Gemini returned invalid JSON",
    ):
        llm_engine.generate_topic_map(syllabus_chunks())


def test_generate_topic_map_rejects_non_dictionary_response(
    monkeypatch,
):
    mock_gemini(monkeypatch, json.dumps(["invalid"]))

    with pytest.raises(
        ValueError,
        match="Invalid topic map response",
    ):
        llm_engine.generate_topic_map(syllabus_chunks())


def test_generate_topic_map_uses_unknown_subject_when_missing(
    monkeypatch,
):
    response = valid_topic_response()
    response["subject"] = ""

    mock_gemini(monkeypatch, json.dumps(response))

    result = llm_engine.generate_topic_map(syllabus_chunks())

    assert result["subject"] == "Unknown Subject"


def test_generate_topic_map_rejects_invalid_topics_structure(
    monkeypatch,
):
    response = {
        "subject": "DBMS",
        "topics": "not a list",
    }

    mock_gemini(monkeypatch, json.dumps(response))

    with pytest.raises(
        ValueError,
        match="Invalid topics structure",
    ):
        llm_engine.generate_topic_map(syllabus_chunks())


def test_generate_topic_map_skips_empty_topic_names(monkeypatch):
    response = {
        "subject": "DBMS",
        "topics": [
            {
                "name": "   ",
                "source_ids": [],
                "subtopics": [],
            }
        ],
    }

    mock_gemini(monkeypatch, json.dumps(response))

    with pytest.raises(
        ValueError,
        match="No valid syllabus topics were generated",
    ):
        llm_engine.generate_topic_map(syllabus_chunks())


def test_generate_topic_map_rejects_missing_topic_sources(
    monkeypatch,
):
    response = valid_topic_response()
    response["topics"][0]["source_ids"] = []

    mock_gemini(monkeypatch, json.dumps(response))

    with pytest.raises(
        ValueError,
        match="Topic has no source citations",
    ):
        llm_engine.generate_topic_map(syllabus_chunks())


def test_generate_topic_map_rejects_invalid_topic_source(
    monkeypatch,
):
    response = valid_topic_response()
    response["topics"][0]["source_ids"] = ["SOURCE_99"]

    mock_gemini(monkeypatch, json.dumps(response))

    with pytest.raises(
        ValueError,
        match="Invalid source reference in topic",
    ):
        llm_engine.generate_topic_map(syllabus_chunks())


def test_generate_topic_map_rejects_missing_subtopic_sources(
    monkeypatch,
):
    response = valid_topic_response()
    response["topics"][0]["subtopics"][0]["source_ids"] = []

    mock_gemini(monkeypatch, json.dumps(response))

    with pytest.raises(
        ValueError,
        match="Subtopic has no source citations",
    ):
        llm_engine.generate_topic_map(syllabus_chunks())


def test_generate_topic_map_rejects_invalid_subtopic_source(
    monkeypatch,
):
    response = valid_topic_response()
    response["topics"][0]["subtopics"][0]["source_ids"] = [
        "SOURCE_99"
    ]

    mock_gemini(monkeypatch, json.dumps(response))

    with pytest.raises(
        ValueError,
        match="Invalid source reference in subtopic",
    ):
        llm_engine.generate_topic_map(syllabus_chunks())


def test_generate_topic_map_merges_duplicate_topics_and_subtopics(
    monkeypatch,
):
    response = {
        "subject": "DBMS",
        "topics": [
            {
                "name": "Database Fundamentals",
                "description": "First description",
                "source_ids": ["SOURCE_1"],
                "subtopics": [
                    {
                        "name": "Database Concepts",
                        "description": "First subtopic description",
                        "source_ids": ["SOURCE_1"],
                    }
                ],
            },
            {
                "name": " database fundamentals ",
                "description": "Second description",
                "source_ids": ["SOURCE_2"],
                "subtopics": [
                    {
                        "name": "database concepts",
                        "description": "Second subtopic description",
                        "source_ids": ["SOURCE_2"],
                    }
                ],
            },
        ],
    }

    mock_gemini(monkeypatch, json.dumps(response))

    result = llm_engine.generate_topic_map(syllabus_chunks())

    assert len(result["topics"]) == 1

    topic = result["topics"][0]

    assert topic["name"] == "Database Fundamentals"
    assert topic["source_ids"] == ["SOURCE_1", "SOURCE_2"]

    assert len(topic["subtopics"]) == 1

    subtopic = topic["subtopics"][0]

    assert subtopic["name"] == "Database Concepts"
    assert subtopic["source_ids"] == ["SOURCE_1", "SOURCE_2"]


def test_generate_topic_map_skips_empty_subtopic_names(
    monkeypatch,
):
    response = valid_topic_response()

    response["topics"][0]["subtopics"].append({
        "name": "   ",
        "description": "",
        "source_ids": [],
    })

    mock_gemini(monkeypatch, json.dumps(response))

    result = llm_engine.generate_topic_map(syllabus_chunks())

    assert len(result["topics"][0]["subtopics"]) == 1


def test_generate_topic_map_preserves_descriptions(monkeypatch):
    response = valid_topic_response()

    mock_gemini(monkeypatch, json.dumps(response))

    result = llm_engine.generate_topic_map(syllabus_chunks())

    assert result["topics"][0]["description"] == (
        "Basic database concepts"
    )

    assert result["topics"][0]["subtopics"][0]["description"] == (
        "Introduction to databases"
    )


def test_generate_topic_map_propagates_gemini_api_error(
    monkeypatch,
):
    def failing_generate_content(**kwargs):
        raise RuntimeError("Gemini API unavailable")

    fake_client = SimpleNamespace(
        models=SimpleNamespace(
            generate_content=failing_generate_content
        )
    )

    monkeypatch.setattr(llm_engine, "client", fake_client)

    with pytest.raises(
        RuntimeError,
        match="Gemini API unavailable",
    ):
        llm_engine.generate_topic_map(syllabus_chunks())


# =====================================================
# QUIZ GENERATION TESTS
# =====================================================

def test_generate_quiz_questions_rejects_empty_topic():
    with pytest.raises(
        ValueError,
        match="Topic cannot be empty",
    ):
        llm_engine.generate_quiz_questions(
            "   ",
            [{"content": "DBMS content"}],
        )


def test_generate_quiz_questions_rejects_empty_context():
    with pytest.raises(
        ValueError,
        match="No study material found for this topic",
    ):
        llm_engine.generate_quiz_questions(
            "DBMS",
            [],
        )


@pytest.mark.parametrize("count", [0, 21])
def test_generate_quiz_questions_rejects_invalid_count(count):
    with pytest.raises(
        ValueError,
        match="Question count must be between 1 and 20",
    ):
        llm_engine.generate_quiz_questions(
            "DBMS",
            [{"content": "DBMS content"}],
            count=count,
        )


def test_generate_quiz_questions_accepts_count_boundaries(
    monkeypatch,
):
    for count in [1, 20]:
        response = {
            "questions": [
                valid_question()
                for _ in range(count)
            ]
        }

        mock_gemini(monkeypatch, json.dumps(response))

        result = llm_engine.generate_quiz_questions(
            "DBMS",
            [{"content": "DBMS content"}],
            count=count,
        )

        assert len(result["questions"]) == count


def test_generate_quiz_questions_rejects_invalid_difficulty():
    with pytest.raises(
        ValueError,
        match="Difficulty must be easy, medium, or hard",
    ):
        llm_engine.generate_quiz_questions(
            "DBMS",
            [{"content": "DBMS content"}],
            difficulty="expert",
        )


def test_generate_quiz_questions_calls_gemini(monkeypatch):
    response = {
        "questions": [
            valid_question(),
            valid_question(),
        ]
    }

    captured = mock_gemini(
        monkeypatch,
        json.dumps(response),
    )

    result = llm_engine.generate_quiz_questions(
        "DBMS",
        syllabus_chunks(),
        count=2,
        difficulty="medium",
    )

    assert len(result["questions"]) == 2
    assert captured["model"] == llm_engine.MODEL_NAME
    assert "DBMS" in captured["contents"]
    assert "SOURCE_1" in captured["contents"]
    assert "SOURCE_2" in captured["contents"]


def test_generate_quiz_questions_uses_required_json_configuration(
    monkeypatch,
):
    response = {
        "questions": [
            valid_question(),
        ]
    }

    captured = mock_gemini(
        monkeypatch,
        json.dumps(response),
    )

    llm_engine.generate_quiz_questions(
        "DBMS",
        syllabus_chunks(),
        count=1,
        difficulty="hard",
    )

    config = captured["config"]

    assert config.response_mime_type == "application/json"
    assert config.response_schema == llm_engine.QUIZ_SCHEMA
    assert config.temperature == 0.3


def test_generate_quiz_questions_rejects_empty_response(
    monkeypatch,
):
    mock_gemini(monkeypatch, None)

    with pytest.raises(
        RuntimeError,
        match="Gemini returned an empty quiz response",
    ):
        llm_engine.generate_quiz_questions(
            "DBMS",
            syllabus_chunks(),
            count=2,
        )


def test_generate_quiz_questions_rejects_invalid_json(
    monkeypatch,
):
    mock_gemini(monkeypatch, "{invalid json")

    with pytest.raises(
        RuntimeError,
        match="Gemini returned invalid quiz JSON",
    ):
        llm_engine.generate_quiz_questions(
            "DBMS",
            syllabus_chunks(),
            count=2,
        )


def test_generate_quiz_questions_rejects_wrong_question_count(
    monkeypatch,
):
    response = {
        "questions": [valid_question()]
    }

    mock_gemini(monkeypatch, json.dumps(response))

    with pytest.raises(
        ValueError,
        match="Expected 2 questions, received 1",
    ):
        llm_engine.generate_quiz_questions(
            "DBMS",
            syllabus_chunks(),
            count=2,
        )


def test_generate_quiz_questions_rejects_invalid_correct_answer(
    monkeypatch,
):
    question = valid_question()
    question["correct_answer"] = "E"

    mock_gemini(
        monkeypatch,
        json.dumps({"questions": [question]}),
    )

    with pytest.raises(
        ValueError,
        match="Invalid correct answer",
    ):
        llm_engine.generate_quiz_questions(
            "DBMS",
            syllabus_chunks(),
            count=1,
        )


@pytest.mark.parametrize(
    "field",
    [
        "question",
        "option_a",
        "option_b",
        "option_c",
        "option_d",
        "explanation",
    ],
)
def test_generate_quiz_questions_rejects_missing_required_field(
    monkeypatch,
    field,
):
    question = valid_question()
    question[field] = ""

    mock_gemini(
        monkeypatch,
        json.dumps({"questions": [question]}),
    )

    with pytest.raises(
        ValueError,
        match=f"Generated question is missing {field}",
    ):
        llm_engine.generate_quiz_questions(
            "DBMS",
            syllabus_chunks(),
            count=1,
        )


def test_generate_quiz_questions_rejects_invalid_question_difficulty(
    monkeypatch,
):
    question = valid_question()
    question["difficulty"] = "expert"

    mock_gemini(
        monkeypatch,
        json.dumps({"questions": [question]}),
    )

    with pytest.raises(
        ValueError,
        match="Invalid question difficulty",
    ):
        llm_engine.generate_quiz_questions(
            "DBMS",
            syllabus_chunks(),
            count=1,
        )


def test_generate_quiz_questions_returns_valid_response(
    monkeypatch,
):
    response = {
        "questions": [
            valid_question(),
            valid_question(),
        ]
    }

    mock_gemini(monkeypatch, json.dumps(response))

    result = llm_engine.generate_quiz_questions(
        "DBMS",
        syllabus_chunks(),
        count=2,
        difficulty="medium",
    )

    assert len(result["questions"]) == 2
    assert result["questions"][0]["correct_answer"] == "A"
    assert result["questions"][0]["difficulty"] == "medium"


def test_generate_quiz_questions_propagates_gemini_api_error(
    monkeypatch,
):
    def failing_generate_content(**kwargs):
        raise RuntimeError("Gemini API unavailable")

    fake_client = SimpleNamespace(
        models=SimpleNamespace(
            generate_content=failing_generate_content
        )
    )

    monkeypatch.setattr(llm_engine, "client", fake_client)

    with pytest.raises(
        RuntimeError,
        match="Gemini API unavailable",
    ):
        llm_engine.generate_quiz_questions(
            "DBMS",
            syllabus_chunks(),
            count=2,
        )
