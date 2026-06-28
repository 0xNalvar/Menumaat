"""HTTP page fetcher with configurable timeout, size cap, and content-type guard."""

from __future__ import annotations

import logging

import httpx

from .base import PageFetcher

logger = logging.getLogger(__name__)

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; Menumaat/0.1; +https://github.com/menumaat)"
    ),
    "Accept": "text/html,application/xhtml+xml",
}

_MAX_RESPONSE_BYTES = 5 * 1024 * 1024  # 5 MB — guard against large binaries


class HttpPageFetcher(PageFetcher):
    def __init__(self, timeout: int = 10) -> None:
        self._timeout = timeout

    def fetch(self, url: str) -> str:
        # TODO: respect robots.txt before fetching (MVP gap — tracked in README roadmap)
        try:
            with httpx.Client(timeout=self._timeout, follow_redirects=True) as client:
                with client.stream("GET", url, headers=_HEADERS) as response:
                    response.raise_for_status()
                    content_type = response.headers.get("content-type", "")
                    if content_type and "text/html" not in content_type and "xhtml" not in content_type:
                        raise ValueError(
                            f"Unexpected content-type {content_type!r} from {url}; expected HTML"
                        )
                    chunks: list[bytes] = []
                    total = 0
                    for chunk in response.iter_bytes(chunk_size=65536):
                        total += len(chunk)
                        if total > _MAX_RESPONSE_BYTES:
                            raise ValueError(
                                f"Response from {url} exceeds {_MAX_RESPONSE_BYTES // 1_048_576} MB size limit"
                            )
                        chunks.append(chunk)
                    encoding = response.encoding or "utf-8"
                    return b"".join(chunks).decode(encoding, errors="replace")
        except httpx.HTTPStatusError as exc:
            logger.warning("HTTP %s fetching %s", exc.response.status_code, url)
            raise
        except httpx.RequestError as exc:
            logger.warning("Request error fetching %s: %s", url, exc)
            raise
