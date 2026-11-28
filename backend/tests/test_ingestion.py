import pytest

import ingestion


# =========================================================
# PDF EXTRACTION
# =========================================================

def test_extract_pdf_text_preserves_page_numbers(monkeypatch):
    class FakePage:
        def __init__(self, text):
            self.text = text

        def get_text(self, mode):
            assert mode == "text"
            return self.text

    class FakeDocument:
        def __init__(self):
            self.pages = [
                FakePage(" First page content "),
                FakePage("   "),
                FakePage("Third page content"),
            ]
            self.closed = False

        def __iter__(self):
            return iter(self.pages)

        def close(self):
            self.closed = True

    fake_document = FakeDocument()

    monkeypatch.setattr(
        ingestion.pymupdf,
        "open",
        lambda path: fake_document,
    )

    result = ingestion.extract_pdf_text("sample.pdf")

    assert result == [
        {"page": 1, "text": "First page content"},
        {"page": 3, "text": "Third page content"},
    ]
    assert fake_document.closed is True


# =========================================================
# TXT EXTRACTION
# =========================================================

def test_extract_txt_text_success(tmp_path):
    file_path = tmp_path / "notes.txt"
    file_path.write_text(
        "  DBMS study material  ",
        encoding="utf-8",
    )

    result = ingestion.extract_txt_text(str(file_path))

    assert result == [
        {
            "page": 1,
            "text": "DBMS study material",
        }
    ]


def test_extract_txt_text_empty_file(tmp_path):
    file_path = tmp_path / "empty.txt"
    file_path.write_text("", encoding="utf-8")

    result = ingestion.extract_txt_text(str(file_path))

    assert result == []


def test_extract_txt_text_replaces_invalid_utf8(tmp_path):
    file_path = tmp_path / "invalid.txt"
    file_path.write_bytes(b"DBMS \xff notes")

    result = ingestion.extract_txt_text(str(file_path))

    assert len(result) == 1
    assert "\ufffd" in result[0]["text"]


# =========================================================
# TEXT NORMALIZATION
# =========================================================

def test_normalize_text_rejoins_hyphenated_words():
    text = "data-\nbase management"

    result = ingestion.normalize_text(text)

    assert result == "database management"


def test_normalize_text_normalizes_whitespace():
    text = "DBMS   is\t a system."

    result = ingestion.normalize_text(text)

    assert result == "DBMS is a system."


def test_normalize_text_preserves_paragraph_boundaries():
    text = "First paragraph.\n\n\nSecond paragraph."

    result = ingestion.normalize_text(text)

    assert result == "First paragraph.\n\nSecond paragraph."


def test_normalize_text_joins_ordinary_line_wraps():
    text = "Database\nmanagement system"

    result = ingestion.normalize_text(text)

    assert result == "Database management system"


def test_normalize_text_empty_input():
    assert ingestion.normalize_text("   ") == ""


# =========================================================
# SENTENCE SPLITTING
# =========================================================

def test_split_into_sentences():
    text = "First sentence. Second sentence! Third sentence?"

    result = ingestion.split_into_sentences(text, 100)

    assert result == [
        "First sentence.",
        "Second sentence!",
        "Third sentence?",
    ]


def test_split_into_sentences_skips_empty_units():
    text = "First sentence.   Second sentence."

    result = ingestion.split_into_sentences(text, 100)

    assert result == [
        "First sentence.",
        "Second sentence.",
    ]


def test_split_long_sentence_by_words():
    text = "one two three four five"

    result = ingestion.split_into_sentences(text, 7)

    assert result == [
        "one two",
        "three",
        "four",
        "five",
    ]


def test_split_into_sentences_skips_whitespace_only_unit():
    result = ingestion.split_into_sentences("   ", 100)

    assert result == []


# =========================================================
# CHUNKING
# =========================================================

def test_chunk_text_empty_input():
    assert ingestion.chunk_text("   ") == []


def test_chunk_text_rejects_invalid_chunk_size():
    with pytest.raises(ValueError, match="Invalid chunk size or overlap"):
        ingestion.chunk_text("Some text", chunk_size=0)


def test_chunk_text_rejects_negative_overlap():
    with pytest.raises(ValueError, match="Invalid chunk size or overlap"):
        ingestion.chunk_text("Some text", chunk_size=100, overlap=-1)


def test_chunk_text_rejects_overlap_equal_to_chunk_size():
    with pytest.raises(ValueError, match="Overlap must be smaller"):
        ingestion.chunk_text("Some text", chunk_size=100, overlap=100)


def test_chunk_text_creates_sentence_aware_chunks():
    text = (
        "First sentence. "
        "Second sentence. "
        "Third sentence."
    )

    result = ingestion.chunk_text(
        text,
        chunk_size=34,
        overlap=16,
    )

    assert len(result) == 2
    assert result[0] == "First sentence. Second sentence."
    assert result[1] == "Second sentence. Third sentence."


def test_chunk_text_without_overlap():
    text = (
        "First sentence. "
        "Second sentence. "
        "Third sentence."
    )

    result = ingestion.chunk_text(
        text,
        chunk_size=34,
        overlap=0,
    )

    assert len(result) == 2
    assert result[0] == "First sentence. Second sentence."
    assert result[1] == "Third sentence."


def test_chunk_text_splits_long_sentences():
    text = "one two three four five"

    result = ingestion.chunk_text(
        text,
        chunk_size=7,
        overlap=0,
    )

    assert result == [
        "one two",
        "three",
        "four",
        "five",
    ]


# =========================================================
# DOCUMENT PROCESSING
# =========================================================

def test_process_document_pdf(monkeypatch):
    monkeypatch.setattr(
        ingestion,
        "extract_pdf_text",
        lambda path: [
            {"page": 1, "text": "First PDF page."},
            {"page": 3, "text": "Third PDF page."},
        ],
    )

    result = ingestion.process_document(
        file_path="sample.pdf",
        filename="sample.pdf",
        doc_type="syllabus",
    )

    assert len(result) == 2

    assert result[0] == {
        "text": "First PDF page.",
        "metadata": {
            "filename": "sample.pdf",
            "doc_type": "syllabus",
            "page": 1,
            "chunk_index": 0,
        },
    }

    assert result[1]["metadata"]["page"] == 3
    assert result[1]["metadata"]["chunk_index"] == 0


def test_process_document_txt(monkeypatch):
    monkeypatch.setattr(
        ingestion,
        "extract_txt_text",
        lambda path: [
            {"page": 1, "text": "DBMS study material."}
        ],
    )

    result = ingestion.process_document(
        file_path="notes.txt",
        filename="notes.txt",
        doc_type="notes",
    )

    assert len(result) == 1
    assert result[0]["text"] == "DBMS study material."
    assert result[0]["metadata"] == {
        "filename": "notes.txt",
        "doc_type": "notes",
        "page": 1,
        "chunk_index": 0,
    }


def test_process_document_rejects_unsupported_extension():
    with pytest.raises(
        ValueError,
        match="Only PDF and TXT files are supported",
    ):
        ingestion.process_document(
            file_path="sample.docx",
            filename="sample.docx",
            doc_type="notes",
        )


def test_process_document_empty_document(monkeypatch):
    monkeypatch.setattr(
        ingestion,
        "extract_txt_text",
        lambda path: [],
    )

    result = ingestion.process_document(
        file_path="empty.txt",
        filename="empty.txt",
        doc_type="notes",
    )

    assert result == []
