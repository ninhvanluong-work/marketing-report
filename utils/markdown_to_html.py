"""Convert Markdown sang HTML đẹp để gửi email."""

import re


def markdown_to_html(md: str) -> str:
    """
    Convert Markdown cơ bản sang HTML có style inline.
    Không dùng thư viện ngoài để giảm dependency — chỉ cần dùng
    markdown2 hoặc mistune nếu muốn xử lý phức tạp hơn.
    """
    lines = md.split("\n")
    html_lines = []
    in_table = False
    in_code = False
    table_header_done = False

    for line in lines:
        # Code block
        if line.strip().startswith("```"):
            if not in_code:
                html_lines.append('<pre style="background:#f4f4f4;padding:12px;border-radius:6px;overflow-x:auto;font-size:13px;">')
                in_code = True
            else:
                html_lines.append("</pre>")
                in_code = False
            continue

        if in_code:
            html_lines.append(_escape(line))
            continue

        # Table rows
        if "|" in line and line.strip().startswith("|"):
            if not in_table:
                html_lines.append(
                    '<table style="border-collapse:collapse;width:100%;margin:12px 0;font-size:14px;">'
                )
                in_table = True
                table_header_done = False

            if re.match(r"\|[-| :]+\|", line):
                # Separator row — close thead, open tbody
                html_lines.append("</thead><tbody>")
                table_header_done = True
                continue

            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            tag = "th" if not table_header_done else "td"
            th_style = 'style="background:#1a73e8;color:#fff;padding:8px 12px;text-align:left;"'
            td_style = 'style="padding:8px 12px;border-bottom:1px solid #e0e0e0;"'
            style = th_style if tag == "th" else td_style

            row_html = "".join(f"<{tag} {style}>{_inline(c)}</{tag}>" for c in cells)

            if tag == "th":
                html_lines.append(f"<thead><tr>{row_html}</tr>")
            else:
                html_lines.append(f"<tr>{row_html}</tr>")
            continue
        elif in_table:
            html_lines.append("</tbody></table>")
            in_table = False

        # Headings
        h_match = re.match(r"^(#{1,4})\s+(.*)", line)
        if h_match:
            level = len(h_match.group(1))
            text = _inline(h_match.group(2))
            sizes = {1: "26px", 2: "22px", 3: "18px", 4: "16px"}
            margins = {1: "28px 0 8px", 2: "24px 0 6px", 3: "20px 0 4px", 4: "16px 0 4px"}
            colors = {1: "#1a73e8", 2: "#1a73e8", 3: "#333", 4: "#444"}
            style = f'style="font-size:{sizes[level]};color:{colors[level]};margin:{margins[level]};font-weight:600;"'
            html_lines.append(f"<h{level} {style}>{text}</h{level}>")
            continue

        # Horizontal rule
        if re.match(r"^-{3,}$|^\*{3,}$", line.strip()):
            html_lines.append('<hr style="border:none;border-top:1px solid #e0e0e0;margin:16px 0;">')
            continue

        # Blockquote
        if line.startswith(">"):
            text = _inline(line[1:].strip())
            html_lines.append(
                f'<blockquote style="border-left:4px solid #1a73e8;padding:8px 16px;'
                f'margin:12px 0;color:#555;background:#f8f9ff;">{text}</blockquote>'
            )
            continue

        # Bullet list
        if re.match(r"^[-*+]\s+", line):
            text = _inline(re.sub(r"^[-*+]\s+", "", line))
            html_lines.append(f'<li style="margin:4px 0;padding-left:4px;">{text}</li>')
            continue

        # Numbered list
        if re.match(r"^\d+\.\s+", line):
            text = _inline(re.sub(r"^\d+\.\s+", "", line))
            html_lines.append(f'<li style="margin:4px 0;">{text}</li>')
            continue

        # Empty line
        if not line.strip():
            html_lines.append("<br>")
            continue

        # Normal paragraph
        html_lines.append(f'<p style="margin:6px 0;line-height:1.7;">{_inline(line)}</p>')

    if in_table:
        html_lines.append("</tbody></table>")

    body = "\n".join(html_lines)

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
</head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
             max-width:800px;margin:0 auto;padding:24px;color:#333;background:#fff;">
{body}
<footer style="margin-top:32px;padding-top:16px;border-top:1px solid #eee;
               font-size:12px;color:#999;text-align:center;">
  Powered by Claude AI &bull; Market Intelligence Bot
</footer>
</body>
</html>"""


def _inline(text: str) -> str:
    """Convert inline markdown (bold, italic, code, links)."""
    # Bold
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"__(.+?)__", r"<strong>\1</strong>", text)
    # Italic
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    # Inline code
    text = re.sub(
        r"`(.+?)`",
        r'<code style="background:#f4f4f4;padding:2px 6px;border-radius:3px;font-size:13px;">\1</code>',
        text,
    )
    # Links
    text = re.sub(
        r"\[(.+?)\]\((.+?)\)",
        r'<a href="\2" style="color:#1a73e8;">\1</a>',
        text,
    )
    return text


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
