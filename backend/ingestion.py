
from pathlib import Path
import re
import pymupdf


def extract_pdf_text(file_path: str):
    """Extract PDF text while preserving page numbers."""

    extracted_pages = []
    document = pymupdf.open(file_path)

    try:
        for page_number, page in enumerate(document, start=1):
            text = page.get_text("text").strip()

            if text:
                extracted_pages.append({
                    "page": page_number,
                    "text": text
                })
    finally:
        document.close()

    return extracted_pages


def extract_txt_text(file_path: str):
    """Extract text from TXT files."""

    text = Path(file_path).read_text(
        encoding="utf-8",
        errors="replace"
    ).strip()

    return [{"page": 1, "text": text}] if text else []


def normalize_text(text: str):
    """Normalize PDF line breaks and whitespace."""

    # Rejoin words split by PDF line wrapping.
    text = re.sub(
        r"(?<=[A-Za-z])-\s*\n\s*(?=[a-z])",
        "",
        text
    )

    # Normalize whitespace.
    text = re.sub(r"[ \t]+", " ", text)

    # Preserve paragraph boundaries.
    text = re.sub(r"\n\s*\n+", "\n\n", text)

    # Join ordinary line wraps.
    text = re.sub(r"(?<!\n)\n(?!\n)", " ", text)

    return text.strip()


def split_into_sentences(text: str, chunk_size: int):
    """Split text into sentence-sized units."""

    sentences = re.split(
        r"(?<=[.!?])\s+",
        text
    )

    units = []

    for sentence in sentences:
        sentence = sentence.strip()

        if not sentence:
            continue

        # Split unusually long sentences by words.
        if len(sentence) > chunk_size:
            words = sentence.split()
            current = []

            for word in words:
                candidate = " ".join(current + [word])

                if len(candidate) > chunk_size and current:
                    units.append(" ".join(current))
                    current = [word]
                else:
                    current.append(word)

            if current:
                units.append(" ".join(current))

        else:
            units.append(sentence)

    return units


def chunk_text(
    text: str,
    chunk_size: int = 700,
    overlap: int = 100
):
    """
    Create sentence-aware overlapping chunks.

    Avoids splitting words and sentences whenever possible.
    """

    if chunk_size <= 0 or overlap < 0:
        raise ValueError("Invalid chunk size or overlap")

    if overlap >= chunk_size:
        raise ValueError("Overlap must be smaller than chunk size")

    normalized = normalize_text(text)

    if not normalized:
        return []

    units = split_into_sentences(
        normalized,
        chunk_size
    )

    chunks = []
    start = 0

    while start < len(units):

        current = []
        current_length = 0
        end = start

        while end < len(units):

            unit = units[end]

            added_length = len(unit) + (
                1 if current else 0
            )

            if current and current_length + added_length > chunk_size:
                break

            current.append(unit)
            current_length += added_length
            end += 1

        chunks.append(" ".join(current))

        if end >= len(units):
            break

        # Carry trailing sentences into the next chunk.
        overlap_length = 0
        next_start = end

        for index in range(end - 1, start - 1, -1):

            unit_length = len(units[index])

            added_length = unit_length + (
                1 if overlap_length else 0
            )

            if overlap_length + added_length > overlap:
                break

            overlap_length += added_length
            next_start = index

        # Guarantee forward progress.
        start = max(start + 1, next_start)

    return chunks


def process_document(
    file_path: str,
    filename: str,
    doc_type: str
):
    """Extract, chunk and attach source metadata."""

    extension = Path(filename).suffix.lower()

    if extension == ".pdf":
        pages = extract_pdf_text(file_path)

    elif extension == ".txt":
        pages = extract_txt_text(file_path)

    else:
        raise ValueError(
            "Only PDF and TXT files are supported"
        )

    processed_chunks = []

    for page_data in pages:

        page_chunks = chunk_text(
            page_data["text"],
            chunk_size=700,
            overlap=100
        )

        for index, content in enumerate(page_chunks):

            processed_chunks.append({
                "text": content,
                "metadata": {
                    "filename": filename,
                    "doc_type": doc_type,
                    "page": page_data["page"],
                    "chunk_index": index
                }
            })

    return processed_chunks

