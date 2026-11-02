import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.models import ChatMessage, ChatSession, User
from app.llm.groq_provider import LLMProviderError
from app.db.session import get_db
from app.schemas import ChatMessageRead, ChatRequest, ChatResponse, ChatSessionCreate, ChatSessionRead
from app.services.chat_service import answer_question

router = APIRouter()


@router.post("", response_model=ChatResponse)
@router.post("/ask", response_model=ChatResponse)
def chat(payload: ChatRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
	try:
		# The .env admin credential has no real user row (id == 0), so it
		# cannot persist chat history and must ignore session_id.
		user_id = None if user.id == 0 else user.id
		return answer_question(db, payload.message, user_id, None if user.id == 0 else payload.session_id)
	except ValueError as exc:
		status_code = 400 if "empty" in str(exc).lower() else 403
		raise HTTPException(status_code=status_code, detail=str(exc)) from exc
	except LLMProviderError as exc:
		raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/sessions", response_model=ChatSessionRead, status_code=status.HTTP_201_CREATED)
def create_session(payload: ChatSessionCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
	if user.id == 0:
		raise HTTPException(status_code=403, detail="Admin chat history is not persisted")
	session = ChatSession(user_id=user.id, title=payload.title)
	db.add(session)
	db.commit()
	db.refresh(session)
	return session


@router.get("/sessions", response_model=list[ChatSessionRead])
def list_sessions(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
	if user.id == 0:
		return []
	return list(db.scalars(select(ChatSession).where(ChatSession.user_id == user.id).order_by(ChatSession.created_at.desc())))


@router.get("/sessions/{session_id}", response_model=list[ChatMessageRead])
def get_session(session_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
	if user.id == 0:
		raise HTTPException(status_code=403, detail="Admin chat history is not persisted")
	session = db.get(ChatSession, session_id)
	if not session or session.user_id != user.id:
		raise HTTPException(status_code=404, detail="Chat session not found")
	messages = list(db.scalars(select(ChatMessage).where(ChatMessage.session_id == session_id).order_by(ChatMessage.created_at)))
	return [ChatMessageRead(id=item.id, session_id=item.session_id, question=item.question,
				answer=item.answer, source_references=json.loads(item.source_references))
		for item in messages]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(session_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
	if user.id == 0:
		raise HTTPException(status_code=403, detail="Admin chat history is not persisted")
	session = db.get(ChatSession, session_id)
	if not session or session.user_id != user.id:
		raise HTTPException(status_code=404, detail="Chat session not found")
	db.delete(session)
	db.commit()


@router.delete("/sessions/{session_id}/messages/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_message(session_id: int, message_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
	if user.id == 0:
		raise HTTPException(status_code=403, detail="Admin chat history is not persisted")
	session = db.get(ChatSession, session_id)
	if not session or session.user_id != user.id:
		raise HTTPException(status_code=404, detail="Chat session not found")
	message = db.get(ChatMessage, message_id)
	if not message or message.session_id != session_id:
		raise HTTPException(status_code=404, detail="Chat message not found")
	db.delete(message)
	db.commit()
