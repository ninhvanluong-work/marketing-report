"""
GetYourGuide scraper.

GetYourGuide có structured data (JSON-LD) trong HTML và một số API public.
"""

import json
import logging
import re

import httpx
from bs4 import BeautifulSoup

from .base import BaseScraper, TourItem

logger = logging.getLogger(__name__)


class GetYourGuideScraper(BaseScraper):
    SOURCE_NAME = "getyourguide"

    SEARCH_URL = "https://www.getyourguide.com/s/?q={keyword}&searchSource=3"

    async def _scrape_keyword(
        self, client: httpx.AsyncClient, keyword: str
    ) -> list[TourItem]:
        url = self.SEARCH_URL.format(keyword=keyword.replace(" ", "+"))
        resp = await self._safe_get(client, url, headers={"Referer": "https://www.getyourguide.com/"})
        if not resp:
            return []

        items = self._parse_html(resp.text, keyword)
        return items

    def _parse_html(self, html: str, keyword: str) -> list[TourItem]:
        items: list[TourItem] = []
        soup = BeautifulSoup(html, "html.parser")

        # 1. JSON-LD structured data (GetYourGuide nhúng vào HTML)
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
                extracted = self._extract_jsonld(data, keyword)
                items.extend(extracted)
            except (json.JSONDecodeError, Exception):
                pass

        if items:
            return items[:self.max_items]

        # 2. Fallback: CSS selectors
        cards = (
            soup.select("[data-testid='activity-card']")
            or soup.select(".activity-card")
            or soup.select("article[class*='tour']")
            or soup.select("li[class*='result']")
        )

        for card in cards[:self.max_items]:
            try:
                title_el = card.select_one("h2, h3, [data-testid='activity-name']")
                title = title_el.get_text(strip=True) if title_el else ""
                if not title:
                    continue

                link_el = card.select_one("a[href]")
                href = link_el["href"] if link_el else ""
                url = href if href.startswith("http") else "https://www.getyourguide.com" + href

                price_el = card.select_one("[class*='price'], [data-testid*='price']")
                price = price_el.get_text(strip=True) if price_el else ""

                rating_el = card.select_one("[class*='rating'], [aria-label*='rating']")
                rating_text = rating_el.get_text(strip=True) if rating_el else ""
                rating_match = re.search(r"[\d.]+", rating_text)
                rating = float(rating_match.group()) if rating_match else 0.0

                review_el = card.select_one("[class*='review'], [data-testid*='review']")
                review_text = review_el.get_text(strip=True) if review_el else "0"
                review_match = re.search(r"[\d,]+", review_text.replace(",", ""))
                review_count = int(review_match.group().replace(",", "")) if review_match else 0

                items.append(TourItem(
                    source=self.SOURCE_NAME,
                    title=title,
                    url=url,
                    price=price,
                    rating=rating,
                    review_count=review_count,
                    location=keyword,
                ))
            except Exception as exc:
                logger.debug(f"[getyourguide] card error: {exc}")

        return items

    def _extract_jsonld(self, data: dict | list, keyword: str) -> list[TourItem]:
        items = []
        nodes = data if isinstance(data, list) else [data]

        for node in nodes:
            t = node.get("@type", "")
            if t not in ("TouristAttraction", "Product", "Event", "ExperienceActivity"):
                # Có thể là ItemList
                for sub in node.get("itemListElement", []):
                    item_node = sub.get("item") or sub
                    items.extend(self._extract_jsonld(item_node, keyword))
                continue

            name = node.get("name", "")
            if not name:
                continue

            price_spec = node.get("offers", {}) or {}
            if isinstance(price_spec, list):
                price_spec = price_spec[0] if price_spec else {}

            price = ""
            if price_spec:
                amount = price_spec.get("price", "")
                currency = price_spec.get("priceCurrency", "USD")
                if amount:
                    price = f"{currency} {amount}"

            agg = node.get("aggregateRating", {}) or {}
            rating = float(agg.get("ratingValue", 0) or 0)
            review_count = int(agg.get("reviewCount", 0) or 0)

            url = node.get("url", "")

            items.append(TourItem(
                source=self.SOURCE_NAME,
                title=name,
                url=url,
                price=price,
                rating=rating,
                review_count=review_count,
                description=node.get("description", ""),
                location=node.get("address", {}).get("addressLocality", keyword) if isinstance(node.get("address"), dict) else keyword,
            ))

        return items
