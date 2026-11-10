import pytest

from app.services.chunking import chunk_pages
from app.services.document_loader import validate_upload
from app.services.embedding import embed
from app.services.vector_store import _cosine_similarity, _hybrid_score


@pytest.mark.parametrize(
    ("filename", "content_type"),
    [
        ("policy.pdf", "application/pdf"),
        ("policy.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        ("policy.txt", "text/plain"),
        ("policy.md", "text/markdown"),
        ("policy.markdown", "text/markdown"),
    ],
)
def test_upload_validation_accepts_supported_document_formats(filename, content_type):
    validate_upload(filename, content_type, size_bytes=100, max_size_mb=1)


def test_upload_validation_accepts_markdown_and_rejects_large_files():
    validate_upload("policy.md", "text/markdown", 10, 1)
    with pytest.raises(ValueError, match="exceeds"):
        validate_upload("policy.md", "text/markdown", 2 * 1024 * 1024, 1)


def test_upload_validation_rejects_unknown_extension():
    with pytest.raises(ValueError, match="Only PDF"):
        validate_upload("policy.exe", "application/octet-stream", 10, 1)


def test_chunking_preserves_page_metadata_and_embeddings_are_normalized():
    chunks = chunk_pages([(3, "one two three four five")], chunk_size=3, overlap=1)
    assert chunks[0][0] == 3
    vector = embed("course registration")
    assert sum(value * value for value in vector) == pytest.approx(1)


def test_cosine_similarity_handles_empty_or_zero_vectors():
    assert _cosine_similarity([], [1.0]) is None
    assert _cosine_similarity([0.0, 0.0], [1.0, 0.0]) is None
    assert _cosine_similarity([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1)


def test_chunking_applies_overlap_and_keeps_page_metadata():
    chunks = chunk_pages(
        [(5, "one two three four five six"), (6, "seven eight")],
        chunk_size=4,
        overlap=2,
    )

    assert chunks == [
        (5, "one two three four"),
        (5, "three four five six"),
        (6, "seven eight"),
    ]


def test_embedding_is_384_dimensional_and_normalized():
    vector = embed("course registration requirements")

    assert len(vector) == 384
    assert sum(value * value for value in vector) == pytest.approx(1, abs=1e-5)


def test_hybrid_score_rewards_relevant_keyword_overlap():
    relevant = _hybrid_score(
        "admission document requirements",
        "Admission document requirements are listed here.",
        vector_score=0.5,
    )
    unrelated = _hybrid_score(
        "admission document requirements",
        "Campus transport and library opening hours.",
        vector_score=0.5,
    )

    assert relevant > unrelated
