
import pytest

import rag_engine


class FakeCollection:
    def __init__(self, count_value=0):
        self.count_value = count_value
        self.upsert_calls = []
        self.query_calls = []
        self.get_calls = []
        self.query_result = {
            "documents": [[]],
            "metadatas": [[]],
            "distances": [[]],
        }
        self.get_result = {
            "documents": [],
            "metadatas": [],
        }

    def count(self):
        return self.count_value

    def upsert(self, **kwargs):
        self.upsert_calls.append(kwargs)

    def query(self, **kwargs):
        self.query_calls.append(kwargs)
        return self.query_result

    def get(self, **kwargs):
        self.get_calls.append(kwargs)
        return self.get_result


class FakeChromaClient:
    def __init__(self, collection=None):
        self.collection = collection or FakeCollection()
        self.get_or_create_calls = []

    def get_or_create_collection(self, **kwargs):
        self.get_or_create_calls.append(kwargs)
        return self.collection


@pytest.fixture
def fake_chroma(monkeypatch):
    collection = FakeCollection()
    client = FakeChromaClient(collection)

    monkeypatch.setattr(rag_engine, "client", client)

    return client, collection


# =========================================================
# STUDENT COLLECTION
# =========================================================

def test_get_student_collection_success(fake_chroma):
    client, collection = fake_chroma

    result = rag_engine.get_student_collection(5)

    assert result is collection
    assert client.get_or_create_calls == [
        {
            "name": "student_5_materials",
            "metadata": {
                "description": "Student study materials"
            },
        }
    ]


@pytest.mark.parametrize("student_id", [0, -1, -10])
def test_get_student_collection_rejects_invalid_id(
    fake_chroma,
    student_id,
):
    with pytest.raises(
        ValueError,
        match="Invalid student ID",
    ):
        rag_engine.get_student_collection(student_id)


# =========================================================
# STORE CHUNKS
# =========================================================

def test_store_chunks_empty_list(fake_chroma, monkeypatch):
    client, collection = fake_chroma

    def unexpected_embedding(text):
        pytest.fail("Embedding should not be generated")

    monkeypatch.setattr(
        rag_engine,
        "generate_embedding",
        unexpected_embedding,
    )

    result = rag_engine.store_chunks(1, [])

    assert result == 0
    assert client.get_or_create_calls == []
    assert collection.upsert_calls == []


def test_store_chunks_success(fake_chroma, monkeypatch):
    client, collection = fake_chroma

    monkeypatch.setattr(
        rag_engine,
        "generate_embedding",
        lambda text: [0.1, 0.2, 0.3],
    )

    chunks = [
        {
            "text": "DBMS fundamentals",
            "metadata": {
                "filename": "dbms.pdf",
                "doc_type": "notes",
                "page": 1,
                "chunk_index": 0,
            },
        },
        {
            "text": "Primary keys",
            "metadata": {
                "filename": "dbms.pdf",
                "doc_type": "notes",
                "page": 2,
                "chunk_index": 0,
            },
        },
    ]

    result = rag_engine.store_chunks(7, chunks)

    assert result == 2
    assert len(collection.upsert_calls) == 1

    stored = collection.upsert_calls[0]

    assert stored["documents"] == [
        "DBMS fundamentals",
        "Primary keys",
    ]

    assert stored["embeddings"] == [
        [0.1, 0.2, 0.3],
        [0.1, 0.2, 0.3],
    ]

    assert len(stored["ids"]) == 2
    assert stored["ids"][0] != stored["ids"][1]

    assert stored["metadatas"] == [
        {
            "filename": "dbms.pdf",
            "doc_type": "notes",
            "page": 1,
            "chunk_index": 0,
            "student_id": 7,
        },
        {
            "filename": "dbms.pdf",
            "doc_type": "notes",
            "page": 2,
            "chunk_index": 0,
            "student_id": 7,
        },
    ]


def test_store_chunks_generates_deterministic_ids(
    fake_chroma,
    monkeypatch,
):
    _, collection = fake_chroma

    monkeypatch.setattr(
        rag_engine,
        "generate_embedding",
        lambda text: [0.5, 0.6],
    )

    chunk = {
        "text": "Database normalization",
        "metadata": {
            "filename": "dbms.pdf",
            "doc_type": "notes",
            "page": 3,
            "chunk_index": 1,
        },
    }

    first_result = rag_engine.store_chunks(4, [chunk])
    first_id = collection.upsert_calls[-1]["ids"][0]

    second_result = rag_engine.store_chunks(4, [chunk])
    second_id = collection.upsert_calls[-1]["ids"][0]

    assert first_result == 1
    assert second_result == 1
    assert first_id == second_id


# =========================================================
# RETRIEVE CONTEXT
# =========================================================

def test_retrieve_context_rejects_empty_query(fake_chroma):
    with pytest.raises(
        ValueError,
        match="Query cannot be empty",
    ):
        rag_engine.retrieve_context(
            student_id=1,
            query="   ",
        )


def test_retrieve_context_empty_collection(
    fake_chroma,
    monkeypatch,
):
    client, collection = fake_chroma

    def unexpected_embedding(text):
        pytest.fail("Embedding should not be generated")

    monkeypatch.setattr(
        rag_engine,
        "generate_embedding",
        unexpected_embedding,
    )

    result = rag_engine.retrieve_context(
        student_id=1,
        query="DBMS",
    )

    assert result == []
    assert client.get_or_create_calls
    assert collection.query_calls == []


def test_retrieve_context_success_without_doc_type(
    fake_chroma,
    monkeypatch,
):
    _, collection = fake_chroma

    monkeypatch.setattr(
        rag_engine,
        "generate_embedding",
        lambda text: [0.1, 0.2],
    )

    collection.count_value = 10

    collection.query_result = {
        "documents": [
            ["DBMS fundamentals", "Database keys"]
        ],
        "metadatas": [
            [
                {
                    "filename": "dbms.pdf",
                    "page": 1,
                    "doc_type": "notes",
                },
                {
                    "filename": "keys.pdf",
                    "page": 2,
                    "doc_type": "past_paper",
                },
            ]
        ],
        "distances": [[0.15, 0.25]],
    }

    result = rag_engine.retrieve_context(
        student_id=3,
        query="What is DBMS?",
    )

    assert len(result) == 2

    assert result[0] == {
        "content": "DBMS fundamentals",
        "filename": "dbms.pdf",
        "page": 1,
        "doc_type": "notes",
        "distance": 0.15,
    }

    assert result[1]["content"] == "Database keys"

    query_call = collection.query_calls[0]

    assert query_call["query_embeddings"] == [[0.1, 0.2]]
    assert query_call["n_results"] == 4
    assert query_call["where"] == {"student_id": 3}
    assert query_call["include"] == [
        "documents",
        "metadatas",
        "distances",
    ]


def test_retrieve_context_filters_by_doc_type(
    fake_chroma,
    monkeypatch,
):
    _, collection = fake_chroma

    monkeypatch.setattr(
        rag_engine,
        "generate_embedding",
        lambda text: [0.3, 0.4],
    )

    collection.count_value = 5
    collection.query_result = {
        "documents": [["Syllabus content"]],
        "metadatas": [[
            {
                "filename": "syllabus.pdf",
                "page": 1,
                "doc_type": "syllabus",
            }
        ]],
        "distances": [[0.1]],
    }

    result = rag_engine.retrieve_context(
        student_id=8,
        query="DBMS topics",
        doc_type="syllabus",
    )

    assert len(result) == 1
    assert result[0]["doc_type"] == "syllabus"

    assert collection.query_calls[0]["where"] == {
        "$and": [
            {"student_id": 8},
            {"doc_type": "syllabus"},
        ]
    }


def test_retrieve_context_limits_top_k_to_collection_count(
    fake_chroma,
    monkeypatch,
):
    _, collection = fake_chroma

    monkeypatch.setattr(
        rag_engine,
        "generate_embedding",
        lambda text: [0.1, 0.2],
    )

    collection.count_value = 2

    result = rag_engine.retrieve_context(
        student_id=1,
        query="DBMS",
        top_k=10,
    )

    assert result == []
    assert collection.query_calls[0]["n_results"] == 2


# =========================================================
# RETRIEVE ALL SYLLABUS CHUNKS
# =========================================================

def test_retrieve_all_syllabus_chunks_empty_collection(
    fake_chroma,
):
    _, collection = fake_chroma

    result = rag_engine.retrieve_all_syllabus_chunks(1)

    assert result == []
    assert collection.get_calls == []


def test_retrieve_all_syllabus_chunks_success_and_sorting(
    fake_chroma,
):
    _, collection = fake_chroma

    collection.count_value = 3

    collection.get_result = {
        "documents": [
            "Page 2 content",
            "Another file content",
            "Page 1 content",
        ],
        "metadatas": [
            {
                "filename": "dbms.pdf",
                "page": 2,
                "doc_type": "syllabus",
                "chunk_index": 0,
            },
            {
                "filename": "os.pdf",
                "page": 1,
                "doc_type": "syllabus",
                "chunk_index": 0,
            },
            {
                "filename": "dbms.pdf",
                "page": 1,
                "doc_type": "syllabus",
                "chunk_index": 0,
            },
        ],
    }

    result = rag_engine.retrieve_all_syllabus_chunks(2)

    assert len(result) == 3

    assert [item["filename"] for item in result] == [
        "dbms.pdf",
        "dbms.pdf",
        "os.pdf",
    ]

    assert [item["page"] for item in result] == [
        1,
        2,
        1,
    ]

    assert result[0]["content"] == "Page 1 content"

    assert collection.get_calls[0] == {
        "where": {"doc_type": "syllabus"},
        "include": ["documents", "metadatas"],
    }
