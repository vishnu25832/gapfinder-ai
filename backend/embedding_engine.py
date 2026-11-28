
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise ValueError("GEMINI_API_KEY is missing from .env")

client = genai.Client(
    api_key=API_KEY,
    http_options=types.HttpOptions(
        api_version="v1beta"
    )
)

EMBEDDING_MODEL = "gemini-embedding-2"


def generate_embedding(text: str) -> list[float]:
    """Generate an embedding for a text chunk."""

    if not text.strip():
        raise ValueError("Cannot embed empty text")

    response = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=text
    )

    if not response.embeddings:
        raise RuntimeError("Gemini returned no embedding")

    values = response.embeddings[0].values

    if not values:
        raise RuntimeError("Embedding vector is empty")

    return list(values)


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    """Generate embeddings for multiple text chunks."""

    return [generate_embedding(text) for text in texts]
