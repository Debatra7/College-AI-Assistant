import json

from urllib.request import Request, urlopen
from urllib.error import HTTPError

from app.core.config import get_settings
from app.services.prompt_builder import build_grounded_prompt




class LLMProviderError(RuntimeError):
	"""Raised when the configured answer provider cannot generate a response."""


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
			if exc.fp:
				exc.read()
			raise LLMProviderError(
				f"The AI answer service rejected the request (HTTP {exc.code}). "
				"Check the configured Groq model and API key."
			) from exc
		except Exception as exc:
			raise LLMProviderError(
				"The AI answer service is temporarily unavailable. Please try again later."
			) from exc
