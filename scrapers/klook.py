"""
Klook scraper — sử dụng Klook public search API.

Klook có JSON API endpoint ở /api/search/product. Nếu endpoint này thay đổi,
cần cập nhật BASE_URL và cách parse JSON bên dưới.
"""

import logging
import re

import httpx
from bs4 import BeautifulSoup

from .base import BaseScraper, TourItem

logger = logging.getLogger(__name__)


class KlookScraper(BaseScraper):
    SOURCE_NAME = "klook"

    # Klook search endpoint (public, không cần auth)
    SEARCH_URL = "https://www.klook.com/en-US/search/?query={keyword}"
    API_URL = "https://www.klook.com/api/search/product?query={keyword}&page=1&page_size=20"

    async def _scrape_keyword(
        self, client: httpx.AsyncClient, keyword: str
    ) -> list[TourItem]:
        items: list[TourItem] = []

        # Thử API JSON trước (nhanh và dễ parse)
        api_url = self.API_URL.format(keyword=keyword.replace(" ", "+"))
        resp = await self._safe_get(client, api_url, headers={
            "Accept": "application/json",
            "X-Requested-With": "XMLHttpRequest",
            "Referer": "https://www.klook.com/",
        })

        if resp and resp.headers.get("content-type", "").startswith("application/json"):
            try:
                data = resp.json()
                items = self._parse_api_response(data, keyword)
                if items:
                    return items
            except Exception as exc:
                logger.debug(f"[klook] API parse failed ({exc}), falling back to HTML")

        # Fallback: parse HTML
        html_url = self.SEARCH_URL.format(keyword=keyword.replace(" ", "+"))
        resp = await self._safe_get(client, html_url, headers={"Referer": "https://www.klook.com/"})
        if resp:
            items = self._parse_html(resp.text, keyword)

        return items

    def _parse_api_response(self, data: dict, keyword: str) -> list[TourItem]:
        items = []
        products = (
            data.get("result", {})
                .get("data", {})
                .get("product_list", [])
            or data.get("data", {}).get("productList", [])
            or []
        )
        for p in products:
            title = p.get("name") or p.get("title", "")
            if not title:
                continue
            items.append(TourItem(
                source=self.SOURCE_NAME,
                title=title,
                url="https://www.klook.com" + (p.get("url") or p.get("activityUrl", "")),
                price=self._fmt_price(p.get("price") or p.get("fromPrice")),
                rating=float(p.get("rating") or p.get("avgRating") or 0),
                review_count=int(p.get("review_count") or p.get("reviewCount") or 0),
                description=p.get("short_description") or p.get("description") or "",
                duration=p.get("duration") or p.get("minDuration") or "",
                location=p.get("location") or p.get("city") or keyword,
                category=p.get("category") or p.get("categoryName") or "",
            ))
        return items

    def _parse_html(self, html: str, keyword: str) -> list[TourItem]:
        """Fallback HTML parse khi API không khả dụng."""
        items = []
        soup = BeautifulSoup(html, "html.parser")

        # Selector có thể thay đổi theo version Klook
        cards = (
            soup.select("div[data-testid='activity-card']")
            or soup.select(".search-activity-card")
            or soup.select("article.activity-card")
        )

        for card in cards[:self.max_items]:
            try:
                title_el = card.select_one("h3, h2, .title, [data-testid='title']")
                title = title_el.get_text(strip=True) if title_el else ""
                if not title:
                    continue

                link_el = card.select_one("a[href]")
                url = ""
                if link_el:
                    href = link_el["href"]
                    url = href if href.startswith("http") else "https://www.klook.com" + href

                price_el = card.select_one(".price, [data-testid='price'], .from-price")
                price = price_el.get_text(strip=True) if price_el else ""

                rating_el = card.select_one(".rating, [data-testid='rating']")
                rating_text = rating_el.get_text(strip=True) if rating_el else "0"
                rating = float(re.search(r"[\d.]+", rating_text).group()) if re.search(r"[\d.]+", rating_text) else 0.0

                items.append(TourItem(
                    source=self.SOURCE_NAME,
                    title=title,
                    url=url,
                    price=price,
                    rating=rating,
                    location=keyword,
                ))
            except Exception as exc:
                logger.debug(f"[klook] card parse error: {exc}")

        return items

    @staticmethod
    def _fmt_price(raw) -> str:
        if raw is None:
            return ""
        if isinstance(raw, dict):
            amount = raw.get("amount") or raw.get("value") or ""
            currency = raw.get("currency") or raw.get("currencyCode") or "USD"
            return f"{currency} {amount}"
        return str(raw)
