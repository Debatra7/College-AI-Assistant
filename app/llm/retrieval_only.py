class RetrievalOnlyProvider:
	def answer(self, question: str, context: list[str]) -> str:
		if not context:
			return (
				"I don't have relevant college documents to answer that question. "
				"To enable AI-powered answers, please upload college documents "
				"or switch to the Groq provider by setting LLM_PROVIDER=groq "
				"and providing a GROQ_API_KEY in your .env file."
			)
		return "Based on the college knowledge base:\n\n" + "\n\n".join(context)
