import json
# logging import removed

from app.core.config import get_settings
from app.db.models import ChatMessage, ChatSession
from app.llm.factory import get_provider
from app.services.rag_service import retrieve

# logger definition removed

NO_ANSWER = "I couldn't find relevant information in the approved college documents to answer this question. Please contact the college office for further assistance."


def answer_question(db, question: str, user_id: int | None = None, session_id: int | None = None) -> dict:
    question = question.strip()
    if not question:
        raise ValueError("Question cannot be empty")

    settings = get_settings()
    all_matches = retrieve(db, question, limit=settings.retrieval_top_k)
    matches = [item for item in all_matches if item[2] >= settings.retrieval_min_score]

    sources = [{"document_id": document.id, "filename": document.filename, "page_number": chunk.page_number, "chunk_id": chunk.id} for chunk, document, _ in matches]

    if not matches:
        answer = NO_ANSWER
    else:
        contexts = [match[0].text for match in matches]
        answer = get_provider().answer(question, contexts)

    saved_session_id = session_id
    saved_message_id = None
    if user_id is not None:
        session = db.get(ChatSession, session_id) if session_id is not None else None
        if session is None:
            session = ChatSession(user_id=user_id, title=question[:160])
            db.add(session)
            db.flush()
        elif session.user_id != user_id:
            raise ValueError("Chat session does not belong to the current user")
        message = ChatMessage(session_id=session.id, question=question, answer=answer, source_references=json.dumps(sources))
        db.add(message)
        db.commit()
        db.refresh(message)
        saved_session_id = session.id
        saved_message_id = message.id

    return {"answer": answer, "sources": sources, "session_id": saved_session_id, "message_id": saved_message_id}
