def build_grounded_prompt(question: str, contexts: list[str]) -> str:
    context = "\n\n".join(contexts)
    return (
        "You are a friendly and helpful college assistant. "
        "Answer the question using the provided context from college documents. "
        "If the context does not contain enough information, say so.\n"
        f"\n\nContext:\n{context}\n\nQuestion: {question}"
    )
