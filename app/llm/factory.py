from app.core.config import get_settings
from app.llm.groq_provider import GroqProvider
from app.llm.retrieval_only import RetrievalOnlyProvider


def get_provider():
	settings = get_settings()
	return GroqProvider() if settings.llm_provider.lower() == "groq" and settings.groq_api_key else RetrievalOnlyProvider()
