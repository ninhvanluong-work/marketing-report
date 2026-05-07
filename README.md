# Market Intelligence Bot

Thu thập dữ liệu định kỳ từ **Klook**, **GetYourGuide**, **Viator** → phân tích bằng **Claude AI** hoặc **Gemini AI** → gửi báo cáo qua **Gmail**.

Thiết kế cho **Azure Functions** (Python), chạy mỗi **3 ngày** tự động.

---

## Cấu trúc project

```
market_intelligence/
├── function_app.py          # Entry point Azure Function (Timer Trigger)
├── host.json                # Azure Function runtime config
├── requirements.txt         # Python dependencies
├── local.settings.json      # Biến môi trường LOCAL (không commit)
│
├── scrapers/
│   ├── base.py              # BaseScraper + TourItem dataclass
│   ├── klook.py             # Klook scraper
│   ├── getyourguide.py      # GetYourGuide scraper
│   └── viator.py            # Viator scraper
│
├── analyzer/
│   ├── claude_analyzer.py   # Gọi Claude API, phân tích dữ liệu
│   └── gemini_analyzer.py   # Gọi Gemini API, phân tích dữ liệu
│
├── reporter/
│   ├── report_builder.py    # Tạo Markdown report
│   └── email_sender.py      # Gửi Gmail qua SMTP
│
└── utils/
    ├── config.py            # Đọc environment variables
    └── markdown_to_html.py  # Convert MD → HTML cho email
```

---

## Setup local

### 1. Cài dependencies

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Cấu hình biến môi trường

Tạo file `local.settings.json` và điền các giá trị:

```json
{
  "IsEncrypted": false,
  "Values": {
    "AzureWebJobsStorage": "UseDevelopmentStorage=true",
    "FUNCTIONS_WORKER_RUNTIME": "python",

    "AI_PROVIDER": "claude",
    "ANTHROPIC_API_KEY": "sk-ant-...",
    "CLAUDE_MODEL": "claude-sonnet-4-20250514",
    "GEMINI_API_KEY": "",
    "GEMINI_MODEL": "gemini-2.0-flash",

    "SMTP_USER": "bot@gmail.com",
    "SMTP_PASSWORD": "xxxx xxxx xxxx xxxx",
    "SMTP_HOST": "smtp.gmail.com",
    "SMTP_PORT": "587",

    "REPORT_RECIPIENTS": "a@gmail.com,b@gmail.com",
    "SEARCH_KEYWORDS": "Vietnam tour,Hanoi tour,Ha Long Bay,Hoi An tour",
    "MAX_ITEMS_PER_SOURCE": "20",
    "REQUEST_TIMEOUT": "30",
    "REPORT_LANGUAGE": "Vietnamese",
    "SCRAPERAPI_KEY": ""
  }
}
```

#### Mô tả biến môi trường

| Biến | Bắt buộc | Mặc định | Mô tả |
|------|----------|----------|-------|
| `AI_PROVIDER` | | `claude` | Chọn AI: `claude` hoặc `gemini` |
| `ANTHROPIC_API_KEY` | Khi dùng Claude | | API key từ console.anthropic.com |
| `CLAUDE_MODEL` | | `claude-sonnet-4-20250514` | Model Claude sử dụng |
| `GEMINI_API_KEY` | Khi dùng Gemini | | API key từ Google AI Studio |
| `GEMINI_MODEL` | | `gemini-2.0-flash` | Model Gemini sử dụng |
| `SMTP_USER` | Có | | Gmail account gửi (vd: bot@gmail.com) |
| `SMTP_PASSWORD` | Có | | Gmail App Password (16 ký tự) |
| `SMTP_HOST` | | `smtp.gmail.com` | SMTP server |
| `SMTP_PORT` | | `587` | SMTP port |
| `REPORT_RECIPIENTS` | Có | | Email nhận, phân cách bằng dấu phẩy |
| `SEARCH_KEYWORDS` | | `Vietnam tour,...` | Từ khoá tìm kiếm, phân cách bằng dấu phẩy |
| `MAX_ITEMS_PER_SOURCE` | | `20` | Số tour tối đa mỗi nguồn |
| `REQUEST_TIMEOUT` | | `30` | Timeout HTTP request (giây) |
| `REPORT_LANGUAGE` | | `Vietnamese` | Ngôn ngữ báo cáo |
| `SCRAPERAPI_KEY` | | | API key ScraperAPI (nếu dùng proxy) |

> **Tạo Gmail App Password:**
> Google Account → Security → 2-Step Verification → App passwords
> → Chọn "Mail" + "Windows Computer" → Copy 16 ký tự

### 3. Chạy local

```bash
func start
```

Để test ngay (không cần đợi timer):

```bash
curl -X POST http://localhost:7071/admin/functions/market_intelligence_timer \
  -H "Content-Type: application/json" \
  -d '{}'
```

---

## Deploy lên Azure

### Tạo resources

```bash
az login

az group create --name rg-market-intelligence --location southeastasia

az storage account create \
  --name stmarketintel \
  --resource-group rg-market-intelligence \
  --sku Standard_LRS

az functionapp create \
  --resource-group rg-market-intelligence \
  --consumption-plan-location southeastasia \
  --runtime python \
  --runtime-version 3.11 \
  --functions-version 4 \
  --name func-market-intelligence \
  --storage-account stmarketintel \
  --os-type linux
```

### Set Application Settings

```bash
APP="func-market-intelligence"
RG="rg-market-intelligence"

az functionapp config appsettings set --name $APP --resource-group $RG --settings \
  AI_PROVIDER="claude" \
  ANTHROPIC_API_KEY="sk-ant-..." \
  CLAUDE_MODEL="claude-sonnet-4-20250514" \
  GEMINI_API_KEY="" \
  GEMINI_MODEL="gemini-2.0-flash" \
  SMTP_USER="bot@gmail.com" \
  SMTP_PASSWORD="xxxx xxxx xxxx xxxx" \
  SMTP_HOST="smtp.gmail.com" \
  SMTP_PORT="587" \
  REPORT_RECIPIENTS="a@gmail.com,b@gmail.com" \
  SEARCH_KEYWORDS="Vietnam tour,Hanoi tour,Ha Long Bay,Hoi An tour" \
  MAX_ITEMS_PER_SOURCE="20" \
  REQUEST_TIMEOUT="30" \
  REPORT_LANGUAGE="Vietnamese" \
  SCRAPERAPI_KEY=""
```

> **Bảo mật hơn:** Dùng [Azure Key Vault references](https://learn.microsoft.com/azure/app-service/app-service-key-vault-references) thay vì set trực tiếp.

### Deploy code

```bash
func azure functionapp publish func-market-intelligence
```

---

## Schedule

Cron expression trong `function_app.py`:
```
0 0 */3 * *   →  00:00 UTC mỗi 3 ngày
```

Thay đổi theo nhu cầu:
- Mỗi tuần: `0 0 * * 1` (thứ Hai 00:00)
- Mỗi ngày: `0 0 * * *`

---

## Báo cáo mẫu

Email gửi đến recipients gồm:
- **Subject:** `Báo Cáo Thị Trường Tour — DD/MM/YYYY`
- **Body HTML:** Báo cáo đầy đủ với bảng, heading, highlight
- **Đính kèm:** `market_report_YYYYMMDD.md`

Nội dung báo cáo:
1. Thống kê nhanh (bảng so sánh 3 nền tảng)
2. Phân tích tổng quan thị trường
3. Phân tích cạnh tranh
4. Top sản phẩm nổi bật
5. Xu hướng
6. Cơ hội & Rủi ro
7. Khuyến nghị chiến lược

---

## Lưu ý kỹ thuật

- **Rate limiting:** Scraper tự động delay 1.5s giữa các keyword để tránh bị block
- **Resilience:** Mỗi scraper fail độc lập, không ảnh hưởng các nguồn khác
- **Timeout:** Azure Function timeout = 10 phút (`functionTimeout: 00:10:00` trong `host.json`)
- **Retry:** Tự retry 2 lần với delay 30 giây nếu Function crash (strategy `fixedDelay` trong `host.json`)
- **Selectors:** Website có thể thay đổi HTML structure → cần cập nhật CSS selectors định kỳ
- **ScraperAPI:** Set `SCRAPERAPI_KEY` để route request qua proxy nếu bị block

---

## License

MIT
