"""WebSocket chat handler for College AI Assistant.

This module defines the asynchronous ``handle_chat`` coroutine that manages
incoming WebSocket messages, delegates question answering to the service layer,
and sends JSON events back to the client.
"""

from app.services.chat_service import answer_question

# logger definition removed


async def handle_chat(websocket, db, user_id: int) -> None:
	await websocket.send_json({"event": "ready"})
	try:
		while True:
			message = await websocket.receive_json()
			await websocket.send_json({"event": "processing"})
			try:
				response = answer_question(db, message.get("content", ""), user_id, message.get("session_id"))
				await websocket.send_json({"event": "answer", **response})
			except ValueError as exc:
				await websocket.send_json({"event": "error", "detail": str(exc)})
			except Exception as exc:
				# removed logging error
				await websocket.send_json({"event": "error", "detail": str(exc)})
	except Exception as exc:
		logger.error(f"WebSocket error: {exc}")
		await websocket.close(code=1011, reason="Internal server error")
