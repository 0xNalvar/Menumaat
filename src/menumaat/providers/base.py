"""Abstract provider interfaces."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str


class SearchProvider(ABC):
    @abstractmethod
    def search(self, query: str, max_results: int = 10) -> list[SearchResult]:
        """Return a list of search results for *query*."""


class PageFetcher(ABC):
    @abstractmethod
    def fetch(self, url: str) -> str:
        """Return the raw HTML content of the page at *url*."""
