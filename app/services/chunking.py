def chunk_pages(pages: list[tuple[int | None, str]], chunk_size: int = 350, overlap: int = 70) -> list[tuple[int | None, str]]:
    chunks: list[tuple[int | None, str]] = []
    for page_number, text in pages:
        words = text.split()
        start = 0
        while start < len(words):
            end = min(start + chunk_size, len(words))
            chunks.append((page_number, " ".join(words[start:end])))
            if end == len(words):
                break
            start = end - overlap
    return chunks
