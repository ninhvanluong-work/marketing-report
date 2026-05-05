"""
Viator scraper.

Viator (thuộc TripAdvisor) có public search page và JSON-LD.
Cũng thử GraphQL / fetch endpoint nếu có.
"""

import json
import logging
import re

import httpx
from bs4 import BeautifulSoup

from .base import BaseScraper, TourItem

logger = logging.getLogger(__name__)


class ViatorScraper(BaseScraper):
    SOURCE_NAME = "viator"

    SEARCH_URL = "https://www.viator.com/search/{keyword}"

    async def _scrape_keyword(
        self, client: httpx.AsyncClient, keyword: str
    ) -> list[TourItem]:
        slug = keyword.replace(" ", "-")
        url = self.SEARCH_URL.format(keyword=slug)
        resp = await self._safe_get(client, url, headers={"Referer": "https://www.viator.com/"})
        if not resp:
            return []

        items = self._parse_html(resp.text, keyword)
        return items

    def _parse_html(self, html: str, keyword: str) -> list[TourItem]:
        items: list[TourItem] = []
        soup = BeautifulSoup(html, "html.parser")

        # 1. JSON-LD
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
                items.extend(self._extract_jsonld(data, keyword))
            except Exception:
                pass

        if items:
            return items[:self.max_items]

        # 2. Next.js __NEXT_DATA__ (Viator dùng Next.js)
        next_script = soup.find("script", id="__NEXT_DATA__")
        if next_script:
            try:
                next_data = json.loads(next_script.string or "")
                items = self._extract_next_data(next_data, keyword)
                if items:
                    return items[:self.max_items]
            except Exception as exc:
                logger.debug(f"[viator] __NEXT_DATA__ parse failed: {exc}")

        # 3. Fallback CSS
        cards = (
            soup.select("[data-testid='product-card']")
            or soup.select(".product-card")
            or soup.select("[class*='ProductCard']")
            or soup.select("article[class*='card']")
        )

        for card in cards[:self.max_items]:
            try:
                title_el = card.select_one("h2, h3, [data-testid='title']")
                title = title_el.get_text(strip=True) if title_el else ""
                if not title:
                    continue

                link_el = card.select_one("a[href]")
                href = link_el["href"] if link_el else ""
                url = href if href.startswith("http") else "https://www.viator.com" + href

                price_el = card.select_one("[class*='price'], [data-testid*='price']")
                price = price_el.get_text(strip=True) if price_el else ""

                rating_el = card.select_one("[class*='rating']")
                rating_text = rating_el.get_text(strip=True) if rating_el else "0"
                rating_match = re.search(r"[\d.]+", rating_text)
                rating = float(rating_match.group()) if rating_match else 0.0

                duration_el = card.select_one("[class*='duration'], [data-testid='duration']")
                duration = duration_el.get_text(strip=True) if duration_el else ""

                items.append(TourItem(
                    source=self.SOURCE_NAME,
                    title=title,
                    url=url,
                    price=price,
                    rating=rating,
                    duration=duration,
                    location=keyword,
                ))
            except Exception as exc:
                logger.debug(f"[viator] card error: {exc}")

        return items

    def _extract_jsonld(self, data, keyword: str) -> list[TourItem]:
        items = []
        nodes = data if isinstance(data, list) else [data]
        for node in nodes:
            if not isinstance(node, dict):
                continue
            t = node.get("@type", "")
            if t not in ("TouristAttraction", "Product", "Trip", "TouristTrip"):
                for sub in node.get("itemListElement", []):
                    item_node = sub.get("item") or sub
                    if isinstance(item_node, dict):
                        items.extend(self._extract_jsonld(item_node, keyword))
                continue

            name = node.get("name", "")
            if not name:
                continue

            offers = node.get("offers", {}) or {}
            if isinstance(offers, list):
                offers = offers[0] if offers else {}
            price = ""
            if offers:
                amount = offers.get("price", "")
                currency = offers.get("priceCurrency", "USD")
                if amount:
                    price = f"{currency} {amount}"

            agg = node.get("aggregateRating", {}) or {}
            items.append(TourItem(
                source=self.SOURCE_NAME,
                title=name,
                url=node.get("url", ""),
                price=price,
                rating=float(agg.get("ratingValue", 0) or 0),
                review_count=int(agg.get("reviewCount", 0) or 0),
                description=node.get("description", ""),
                location=keyword,
            ))
        return items

    def _extract_next_data(self, data: dict, keyword: str) -> list[TourItem]:
        """Trích xuất từ __NEXT_DATA__ của Viator Next.js."""
        items = []
        try:
            # Tìm dữ liệu sản phẩm đệ quy trong object
            products = self._find_product_list(data)
            for p in products:
                title = p.get("title") or p.get("name") or ""
                if not title:
                    continue
                items.append(TourItem(
                    source=self.SOURCE_NAME,
                    title=title,
                    url="https://www.viator.com" + (p.get("productUrl") or p.get("url") or ""),
                    price=str(p.get("priceFormatted") or p.get("price") or ""),
                    rating=float(p.get("rating") or p.get("averageRating") or 0),
                    review_count=int(p.get("reviewCount") or p.get("numReviews") or 0),
                    description=p.get("description") or p.get("shortDescription") or "",
                    duration=p.get("duration") or "",
                    location=keyword,
                ))
        except Exception as exc:
            logger.debug(f"[viator] next_data extraction error: {exc}")
        return items

    def _find_product_list(self, obj, depth=0) -> list:
        """Tìm đệ quy list products trong JSON object."""
        if depth > 8:
            return []
        if isinstance(obj, list) and obj and isinstance(obj[0], dict) and "title" in obj[0]:
            return obj
        if isinstance(obj, dict):
            for key, val in obj.items():
                if key in ("products", "results", "items", "tours") and isinstance(val, list):
                    return val
                found = self._find_product_list(val, depth + 1)
                if found:
                    return found
        return []
