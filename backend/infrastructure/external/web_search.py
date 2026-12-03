import logging
from typing import List, Protocol, runtime_checkable

from pydantic import BaseModel

logger = logging.getLogger(__name__)


class WebSearchResult(BaseModel):
    """Normalized web search snippet."""

    title: str
    url: str
    snippet: str


@runtime_checkable
class WebSearchProvider(Protocol):
    """Protocol for external web search providers."""

    def search(self, query: str, max_results: int = 4) -> List[WebSearchResult]: ...


class DuckDuckGoSearchProvider:
    """Free DuckDuckGo search adapter with graceful network failure handling."""

    def __init__(self, timeout: int = 10) -> None:
        self.timeout = timeout

    def search(self, query: str, max_results: int = 4) -> List[WebSearchResult]:
        if not query or not query.strip():
            return []
        try:
            try:
                from ddgs import DDGS
            except ImportError:
                from duckduckgo_search import DDGS

            raw_items = DDGS(timeout=self.timeout).text(
                query.strip(), max_results=max_results
            )
            results: List[WebSearchResult] = []
            for item in raw_items or []:
                title = str(item.get("title") or "").strip()
                url = str(item.get("href") or item.get("url") or "").strip()
                snippet = str(item.get("body") or item.get("snippet") or "").strip()
                if title or snippet:
                    results.append(
                        WebSearchResult(title=title, url=url, snippet=snippet)
                    )
            return results
        except Exception as exc:
            logger.warning("DuckDuckGo search failed for query '%s': %s", query, exc)
            return []
