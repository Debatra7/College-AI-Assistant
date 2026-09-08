import json

from urllib.request import Request, urlopen
from urllib.error import HTTPError

from app.core.config import get_settings
from app.services.prompt_builder import build_grounded_prompt




class GroqProvider:
	def answer(self, question: str, context: list[str]) -> str:
		settings = get_settings()
		prompt = build_grounded_prompt(question, context)
		request = Request(
			"https://api.groq.com/openai/v1/chat/completions",
			data=json.dumps({
				"model": settings.groq_model,
				"messages": [{"role": "user", "content": prompt}],
			}).encode(),
			headers={
				"Authorization": f"Bearer {settings.groq_api_key}",
				"Content-Type": "application/json",
				"User-Agent": "college-ai-assistant/1.0",
			},
		)
		try:
			with urlopen(request, timeout=30) as response:
				return json.loads(response.read())["choices"][0]["message"]["content"]
		except HTTPError as exc:
			body = exc.read().decode() if exc.fp else ""
			if exc.code == 403:
				return (
					f"Sorry, the AI service returned a 403 error. "
					f"Details: {body[:200]}"
				)
			return f"Sorry, an error occurred while contacting the AI service (HTTP {exc.code}). {body[:200]}"
		except Exception as exc:
			return "Sorry, the AI service is temporarily unavailable. Please try again later."
