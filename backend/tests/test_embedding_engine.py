
import os
from types import SimpleNamespace
import importlib
import dotenv

import pytest

# Ensure the module can be imported without a real API key.
# All Gemini calls are mocked in these tests.
os.environ.setdefault("GEMINI_API_KEY", "test-api-key")

import embedding_engine


@pytest.fixture
def mock_gemini(monkeypatch):
    """Replace the real Gemini client with a fake client."""

    class FakeModels:
        def __init__(self):
            self.calls = []

        def embed_content(self, model, contents):
            self.calls.append({
                "model": model,
                "contents": contents,
            })

            return SimpleNamespace(
                embeddings=[
                    SimpleNamespace(values=[0.1, 0.2, 0.3])
                ]
            )

    fake_models = FakeModels()

    fake_client = SimpleNamespace(models=fake_models)

    monkeypatch.setattr(
        embedding_engine,
        "client",
        fake_client,
    )

    return fake_models


# =========================================================
# SINGLE EMBEDDING
# =========================================================

def test_generate_embedding_success(mock_gemini):
    result = embedding_engine.generate_embedding(
        "Database Management System"
    )

    assert result == [0.1, 0.2, 0.3]
    assert mock_gemini.calls == [
        {
            "model": embedding_engine.EMBEDDING_MODEL,
            "contents": "Database Management System",
        }
    ]


def test_generate_embedding_rejects_empty_text(mock_gemini):
    with pytest.raises(
        ValueError,
        match="Cannot embed empty text",
    ):
        embedding_engine.generate_embedding("")

    assert mock_gemini.calls == []


def test_generate_embedding_rejects_whitespace(mock_gemini):
    with pytest.raises(
        ValueError,
        match="Cannot embed empty text",
    ):
        embedding_engine.generate_embedding("   \n\t")

    assert mock_gemini.calls == []


def test_generate_embedding_rejects_no_embeddings(
    monkeypatch,
):
    fake_client = SimpleNamespace(
        models=SimpleNamespace(
            embed_content=lambda **kwargs: SimpleNamespace(
                embeddings=[]
            )
        )
    )

    monkeypatch.setattr(
        embedding_engine,
        "client",
        fake_client,
    )

    with pytest.raises(
        RuntimeError,
        match="Gemini returned no embedding",
    ):
        embedding_engine.generate_embedding("DBMS")


def test_generate_embedding_rejects_empty_vector(
    monkeypatch,
):
    fake_client = SimpleNamespace(
        models=SimpleNamespace(
            embed_content=lambda **kwargs: SimpleNamespace(
                embeddings=[
                    SimpleNamespace(values=[])
                ]
            )
        )
    )

    monkeypatch.setattr(
        embedding_engine,
        "client",
        fake_client,
    )

    with pytest.raises(
        RuntimeError,
        match="Embedding vector is empty",
    ):
        embedding_engine.generate_embedding("DBMS")


def test_generate_embedding_propagates_api_error(
    monkeypatch,
):
    def raise_api_error(**kwargs):
        raise RuntimeError("Gemini API unavailable")

    fake_client = SimpleNamespace(
        models=SimpleNamespace(
            embed_content=raise_api_error
        )
    )

    monkeypatch.setattr(
        embedding_engine,
        "client",
        fake_client,
    )

    with pytest.raises(
        RuntimeError,
        match="Gemini API unavailable",
    ):
        embedding_engine.generate_embedding("DBMS")


# =========================================================
# BATCH EMBEDDINGS
# =========================================================

def test_generate_embeddings_success(mock_gemini):
    texts = [
        "Database Management System",
        "Primary key",
        "Foreign key",
    ]

    result = embedding_engine.generate_embeddings(texts)

    assert result == [
        [0.1, 0.2, 0.3],
        [0.1, 0.2, 0.3],
        [0.1, 0.2, 0.3],
    ]

    assert len(mock_gemini.calls) == 3

    assert [
        call["contents"] for call in mock_gemini.calls
    ] == texts


def test_generate_embeddings_empty_list(mock_gemini):
    result = embedding_engine.generate_embeddings([])

    assert result == []
    assert mock_gemini.calls == []


def test_generate_embeddings_stops_on_invalid_text(
    mock_gemini,
):
    texts = [
        "Valid text",
        "   ",
        "Another valid text",
    ]

    with pytest.raises(
        ValueError,
        match="Cannot embed empty text",
    ):
        embedding_engine.generate_embeddings(texts)

    # The first item is processed; the second fails.
    # The third item is never processed.
    assert len(mock_gemini.calls) == 1
    assert mock_gemini.calls[0]["contents"] == "Valid text"

def test_embedding_engine_rejects_missing_api_key(monkeypatch):
    monkeypatch.setattr(
        dotenv,
        "load_dotenv",
        lambda: None,
    )

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with pytest.raises(
        ValueError,
        match="GEMINI_API_KEY is missing from .env",
    ):
        importlib.reload(embedding_engine)

    # Restore the module so other tests can use it.
    monkeypatch.setenv("GEMINI_API_KEY", "test-api-key")
    importlib.reload(embedding_engine)