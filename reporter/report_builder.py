"""
ReportBuilder — tổng hợp dữ liệu và phân tích AI thành file Markdown hoàn chỉnh.
"""

from datetime import datetime


class ReportBuilder:
    def build(
        self,
        raw_data: dict[str, list[dict]],
        analysis: dict,
        generated_at: datetime,
    ) -> str:
        """Trả về chuỗi Markdown của báo cáo hoàn chỉnh."""

        date_str = generated_at.strftime("%d/%m/%Y %H:%M UTC")
        header = self._build_header(date_str, raw_data, analysis)
        body = analysis.get("analysis_text", "_Không có dữ liệu phân tích._")
        appendix = self._build_appendix(raw_data, analysis)

        return "\n\n".join([header, body, appendix])

    def _build_header(self, date_str: str, raw_data: dict, analysis: dict) -> str:
        total = sum(len(v) for v in raw_data.values())
        summary = analysis.get("summary", {})

        rows = []
        for source in ("klook", "getyourguide", "viator"):
            s = summary.get(source, {})
            rows.append(
                f"| {source.capitalize()} "
                f"| {s.get('count', 0)} "
                f"| {s.get('avg_price', 'N/A')} "
                f"| {s.get('avg_rating', 0):.1f} ⭐ "
                f"| {s.get('price_range', 'N/A')} |"
            )

        table = "\n".join(rows)

        return f"""# 📊 Báo Cáo Phân Tích Thị Trường Tour

> **Ngày tạo:** {date_str}  
> **Tổng sản phẩm thu thập:** {total}  
> **Model AI:** {analysis.get('model', 'Claude')}  
> **Tokens sử dụng:** {analysis.get('input_tokens', 0):,} in / {analysis.get('output_tokens', 0):,} out

---

## 📈 Thống Kê Nhanh

| Nền tảng | Sản phẩm | Giá TB | Rating TB | Khoảng giá |
|----------|----------|--------|-----------|------------|
{table}

---"""

    def _build_appendix(self, raw_data: dict, analysis: dict) -> str:
        lines = [
            "---",
            "",
            "## 📋 Phụ Lục: Top Sản Phẩm Thu Thập",
            "",
        ]

        for source, items in raw_data.items():
            if not items:
                continue
            lines.append(f"### {source.capitalize()}")
            lines.append("")
            lines.append("| # | Tên tour | Giá | Rating | Reviews |")
            lines.append("|---|---------|-----|--------|---------|")

            for i, item in enumerate(items[:5], 1):
                title = (item.get("title") or "")[:60]
                price = item.get("price") or "—"
                rating = f"{item.get('rating', 0):.1f} ⭐" if item.get("rating") else "—"
                reviews = f"{item.get('review_count', 0):,}" if item.get("review_count") else "—"
                lines.append(f"| {i} | {title} | {price} | {rating} | {reviews} |")

            lines.append("")

        lines.extend([
            "---",
            "",
            "_Báo cáo được tạo tự động bởi Market Intelligence Bot — Powered by Claude AI_",
        ])

        return "\n".join(lines)
