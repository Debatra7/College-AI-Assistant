"""FastAPI application entry point for College AI Assistant.

This module sets up the FastAPI app, includes routers, and handles WebSocket connections.
"""
from fastapi import FastAPI, HTTPException, WebSocket
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import get_settings
# Logging disabled; import removed
from app.core.security import user_from_token
from app.db.admin import ensure_admin
from app.db.session import SessionLocal
from app.websocket.chat_handler import handle_chat


settings = get_settings()
# configure_logging call removed

app = FastAPI(title=settings.app_name)
app.include_router(api_router, prefix="/api/v1")
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.on_event("startup")
def seed_admin() -> None:
	db = SessionLocal()
	try:
		ensure_admin(db)
	finally:
		db.close()


@app.get("/health", include_in_schema=False)
def root_health():
	return {"status": "ok"}


@app.get("/health/live", include_in_schema=False)
def root_live():
	return {"status": "ok"}


@app.get("/health/ready", include_in_schema=False)
def root_ready():
	return {"status": "ok"}


@app.get("/", include_in_schema=False)
def index():
	return FileResponse("app/static/index.html")


@app.get("/chat", include_in_schema=False)
def chat_page():
	return FileResponse("app/static/index.html")


@app.get("/admin.html", include_in_schema=False)
def admin_page():
	return FileResponse("app/static/index.html")


@app.get("/staff.html", include_in_schema=False)
def staff_page():
	return FileResponse("app/static/index.html")


@app.get("/student.html", include_in_schema=False)
def student_page():
	return FileResponse("app/static/index.html")


@app.websocket("/ws/chat")
async def chat_socket(websocket: WebSocket):
	token = websocket.query_params.get("token")
	db = SessionLocal()
	if not token:
		db.close()
		await websocket.close(code=1008, reason="Authentication required")
		return
	try:
		user = user_from_token(token, db)
	except HTTPException:
		db.close()
		await websocket.close(code=1008, reason="Invalid authentication credentials")
		return
	await websocket.accept()
	try:
		await handle_chat(websocket, db, user.id)
	finally:
		db.close()
