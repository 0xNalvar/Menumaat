"""Search and page-fetch provider interfaces."""

from .base import PageFetcher, SearchProvider, SearchResult
from .duckduckgo import DuckDuckGoProvider
from .http_fetcher import HttpPageFetcher

__all__ = [
    "PageFetcher",
    "SearchProvider",
    "SearchResult",
    "DuckDuckGoProvider",
    "HttpPageFetcher",
]
