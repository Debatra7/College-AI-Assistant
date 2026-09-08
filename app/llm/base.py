from typing import Protocol


class LLMProvider(Protocol):
	def answer(self, question: str, context: list[str]) -> str: ...
