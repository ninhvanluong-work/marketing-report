"""Base scraper — tất cả scrapers kế thừa class này."""

import logging
import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# Headers giả lập trình duyệt thật để tránh bị block
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9,vi;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


@dataclass
class TourItem:
    """Dữ liệu chuẩn hoá của 1 sản phẩm tour."""
    source: str                          # klook | getyourguide | viator
    title: str
    url: str
    price: str = ""                      # vd: "USD 25.00"
    rating: float = 0.0
    review_count: int = 0
    description: str = ""
    duration: str = ""
    location: str = ""
    category: str = ""
    highlights: list[str] = field(default_factory=list)
    scraped_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "title": self.title,
            "url": self.url,
            "price": self.price,
            "rating": self.rating,
            "review_count": self.review_count,
            "description": self.description,
            "duration": self.duration,
            "location": self.location,
            "category": self.category,
            "highlights": self.highlights,
            "scraped_at": self.scraped_at.isoformat(),
        }


class BaseScraper(ABC):
    SOURCE_NAME: str = "base"

    def __init__(self, config):
        self.config = config
        self.timeout = config.request_timeout
        self.max_items = config.max_items_per_source
        self.keywords = config.search_keywords

    async def scrape(self) -> list[dict]:
        """Scrape tất cả keywords, trả về list of dicts."""
        all_items: list[TourItem] = []

        async with httpx.AsyncClient(
            headers=DEFAULT_HEADERS,
            timeout=self.timeout,
            follow_redirects=True,
        ) as client:
            for keyword in self.keywords:
                try:
                    items = await self._scrape_keyword(client, keyword)
                    all_items.extend(items)
                    logger.debug(f"[{self.SOURCE_NAME}] '{keyword}': {len(items)} items")
                    # Tránh rate-limit
                    await asyncio.sleep(1.5)
                except Exception as exc:
                    logger.warning(f"[{self.SOURCE_NAME}] '{keyword}' failed: {exc}")

        # Giới hạn số items tổng
        trimmed = all_items[: self.max_items]
        return [item.to_dict() for item in trimmed]

    @abstractmethod
    async def _scrape_keyword(
        self, client: httpx.AsyncClient, keyword: str
    ) -> list[TourItem]:
        """Implement cụ thể cho từng nguồn."""
        ...

    async def _safe_get(
        self, client: httpx.AsyncClient, url: str, **kwargs
    ) -> httpx.Response | None:
        try:
            resp = await client.get(url, **kwargs)
            resp.raise_for_status()
            return resp
        except httpx.HTTPStatusError as e:
            logger.warning(f"[{self.SOURCE_NAME}] HTTP {e.response.status_code}: {url}")
        except httpx.RequestError as e:
            logger.warning(f"[{self.SOURCE_NAME}] Request error: {e}")
        return None
