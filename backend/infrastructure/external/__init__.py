"""External API providers (Groq LLM, DuckDuckGo web search)."""

from backend.infrastructure.external.llm_provider import (
    AgentLLMBackend,
    GroqLLMProvider,
)
from backend.infrastructure.external.web_search import (
    DuckDuckGoSearchProvider,
    WebSearchProvider,
    WebSearchResult,
)

__all__ = [
    "AgentLLMBackend",
    "GroqLLMProvider",
    "WebSearchResult",
    "WebSearchProvider",
    "DuckDuckGoSearchProvider",
]
