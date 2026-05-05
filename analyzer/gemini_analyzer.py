"""
Gemini AI Analyzer — gửi dữ liệu đã scrape cho Google Gemini API,
nhận về phân tích thị trường chi tiết.
"""

import json
import logging
import re
from datetime import datetime

import google.generativeai as genai

logger = logging.getLogger(__name__)


class GeminiAnalyzer:
    def __init__(self, api_key: str, model: str = "gemini-2.0-flash"):
        genai.configure(api_key=api_key)
        self.model_name = model
        self._model = genai.GenerativeModel(
            model_name=model,
            system_instruction=self._system_prompt(),
        )

    async def analyze(self, raw_data: dict[str, list[dict]]) -> dict:
        """Phân tích dữ liệu từ 3 nguồn, trả về dict chứa kết quả phân tích."""
        summary = self._summarize_raw(raw_data)
        prompt = self._build_prompt(raw_data, summary)

        logger.info(f"[analyzer] Calling Gemini ({self.model_name})...")
        response = await self._model.generate_content_async(prompt)

        response_text = response.text
        logger.info(f"[analyzer] Got response ({len(response_text)} chars)")

        usage = response.usage_metadata
        return {
            "analysis_text": response_text,
            "model": self.model_name,
            "input_tokens": getattr(usage, "prompt_token_count", 0),
            "output_tokens": getattr(usage, "candidates_token_count", 0),
            "summary": summary,
        }

    def _system_prompt(self) -> str:
        return """Bạn là chuyên gia phân tích thị trường du lịch.
Nhiệm vụ: phân tích dữ liệu từ các nền tảng đặt tour trực tuyến (Klook, GetYourGuide, Viator)
và tạo báo cáo thị trường toàn diện bằng tiếng Việt.

Phong cách: chuyên nghiệp, súc tích, có số liệu cụ thể, kèm nhận định và đề xuất chiến lược.
Format output: Markdown thuần, sử dụng heading, bảng, bullet points hợp lý."""

    def _build_prompt(self, raw_data: dict, summary: dict) -> str:
        condensed = {}
        for source, items in raw_data.items():
            top = items[:10]
            condensed[source] = [
                {k: v for k, v in item.items()
                 if k in ("title", "price", "rating", "review_count",
                          "duration", "location", "category", "description")}
                for item in top
            ]

        data_json = json.dumps(condensed, ensure_ascii=False, indent=2)

        return f"""Hôm nay là {datetime.utcnow().strftime('%d/%m/%Y')}.

## Dữ liệu thu thập được

**Tổng quan:**
- Klook: {summary['klook']['count']} sản phẩm | Giá trung bình: {summary['klook']['avg_price']} | Rating TB: {summary['klook']['avg_rating']:.1f}
- GetYourGuide: {summary['getyourguide']['count']} sản phẩm | Giá trung bình: {summary['getyourguide']['avg_price']} | Rating TB: {summary['getyourguide']['avg_rating']:.1f}
- Viator: {summary['viator']['count']} sản phẩm | Giá trung bình: {summary['viator']['avg_price']} | Rating TB: {summary['viator']['avg_rating']:.1f}

**Chi tiết sản phẩm (top 10 mỗi nguồn):**
```json
{data_json}
```

## Yêu cầu phân tích

Hãy tạo báo cáo phân tích thị trường tour với các mục sau:

### 1. Tổng quan thị trường
- So sánh 3 nền tảng về số lượng sản phẩm, mức giá, chất lượng (rating)
- Xu hướng chung của thị trường

### 2. Phân tích cạnh tranh
- Điểm mạnh/yếu của từng nền tảng
- Bảng so sánh giá cho cùng loại tour (nếu có)
- Nền tảng nào đang chiếm ưu thế và tại sao

### 3. Top sản phẩm nổi bật
- Top 5 tour được đánh giá cao nhất (kèm rating, giá, nguồn)
- Top 5 tour có giá tốt nhất

### 4. Phân tích xu hướng
- Loại tour được cung cấp nhiều nhất
- Phân khúc giá phổ biến
- Thời lượng tour được ưa chuộng

### 5. Cơ hội & Rủi ro
- Khoảng trống thị trường (market gap)
- Cơ hội cho nhà cung cấp mới
- Rủi ro cần lưu ý

### 6. Khuyến nghị chiến lược
- 3-5 đề xuất cụ thể cho doanh nghiệp tour Việt Nam
- Ưu tiên hành động trong 30 ngày tới

Sử dụng số liệu cụ thể từ dữ liệu đã cung cấp khi có thể."""

    def _summarize_raw(self, raw_data: dict) -> dict:
        result = {}
        for source, items in raw_data.items():
            prices = []
            ratings = []
            for item in items:
                price_str = str(item.get("price", ""))
                nums = re.findall(r"[\d.]+", price_str.replace(",", ""))
                if nums:
                    try:
                        prices.append(float(nums[0]))
                    except ValueError:
                        pass

                r = item.get("rating", 0)
                if r and float(r) > 0:
                    ratings.append(float(r))

            avg_price = f"~${sum(prices)/len(prices):.0f}" if prices else "N/A"
            avg_rating = sum(ratings) / len(ratings) if ratings else 0.0

            result[source] = {
                "count": len(items),
                "avg_price": avg_price,
                "avg_rating": avg_rating,
                "price_range": (
                    f"${min(prices):.0f} - ${max(prices):.0f}" if prices else "N/A"
                ),
            }
        return result
