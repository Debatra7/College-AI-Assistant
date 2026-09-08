from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import require_roles
from app.db.models import KnowledgeDocument, User
from app.db.session import get_db
from app.schemas import DocumentRead
from app.services.document_loader import extract_text, validate_upload
from app.services.rag_service import index_document

router = APIRouter(dependencies=[Depends(require_roles("admin", "staff"))])


def mark_document_failed(db: Session, document_id: int, error: Exception) -> KnowledgeDocument:
	document = db.get(KnowledgeDocument, document_id)
	if document is None:
		raise HTTPException(status_code=404, detail="Document not found") from error
	document.status = "failed"
	document.error_message = str(error)
	db.commit()
	db.refresh(document)
	return document


@router.post("", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
async def upload_document(file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(require_roles("admin", "staff"))):
	settings = get_settings()
	max_bytes = settings.max_upload_size_mb * 1024 * 1024
	content = bytearray()
	while chunk := await file.read(64 * 1024):
		content.extend(chunk)
		if len(content) > max_bytes:
			raise HTTPException(status_code=413, detail=f"File exceeds the {settings.max_upload_size_mb} MB limit")
	try:
		validate_upload(file.filename or "", file.content_type or "", len(content), settings.max_upload_size_mb)
	except ValueError as exc:
		raise HTTPException(status_code=400, detail=str(exc)) from exc
	directory = Path(settings.upload_dir)
	directory.mkdir(parents=True, exist_ok=True)
	stored_path = directory / f"{uuid4().hex}{Path(file.filename or 'upload').suffix.lower()}"
	stored_path.write_bytes(content)
	uploader_id = user.id
	document = KnowledgeDocument(title=file.filename or stored_path.name, filename=file.filename or stored_path.name, content_type=file.content_type or "application/octet-stream", storage_path=str(stored_path), size_bytes=len(content), status="processing", uploader_id=uploader_id)
	db.add(document)
	db.commit()
	db.refresh(document)
	document_id = document.id
	try:
		index_document(db, document, extract_text(str(stored_path)))
	except Exception as exc:
		db.rollback()
		mark_document_failed(db, document_id, exc)
		raise HTTPException(status_code=422, detail="Document could not be processed") from exc
	db.refresh(document)
	return document


@router.get("", response_model=list[DocumentRead])
def list_documents(db: Session = Depends(get_db)):
	return list(db.scalars(select(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc())))


@router.post("/index", response_model=list[DocumentRead])
def index_documents(db: Session = Depends(get_db)):
	documents = list(db.scalars(select(KnowledgeDocument).where(KnowledgeDocument.status.in_({"pending", "failed"}))))
	for document in documents:
		document_id = document.id
		document.chunks.clear()
		document.status = "processing"
		document.error_message = None
		try:
			index_document(db, document, extract_text(document.storage_path))
		except Exception as exc:
			db.rollback()
			mark_document_failed(db, document_id, exc)
	return documents


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: int, db: Session = Depends(get_db)):
	document = db.get(KnowledgeDocument, document_id)
	if not document:
		raise HTTPException(status_code=404, detail="Document not found")
	path = Path(document.storage_path)
	db.delete(document)
	db.commit()
	path.unlink(missing_ok=True)


@router.post("/{document_id}/reindex", response_model=DocumentRead)
def reindex_document(document_id: int, db: Session = Depends(get_db)):
	document = db.get(KnowledgeDocument, document_id)
	if not document:
		raise HTTPException(status_code=404, detail="Document not found")
	document_id = document.id
	document.chunks.clear()
	document.status = "processing"
	document.error_message = None
	db.commit()
	try:
		index_document(db, document, extract_text(document.storage_path))
	except Exception as exc:
		db.rollback()
		mark_document_failed(db, document_id, exc)
		raise HTTPException(status_code=422, detail="Document could not be processed") from exc
	db.refresh(document)
	return document
