# 🌏 Market Intelligence Bot

Thu thập dữ liệu định kỳ từ **Klook**, **GetYourGuide**, **Viator** → phân tích bằng **Claude AI** → gửi báo cáo qua **Gmail**.

Thiết kế cho **Azure Functions** (Python), chạy mỗi **3 ngày** tự động.

---

## 📁 Cấu trúc project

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
│   └── claude_analyzer.py   # Gọi Claude API, phân tích dữ liệu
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

## ⚙️ Setup local

### 1. Cài dependencies

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install azure-functions-core-tools  # Azure Functions CLI
```

### 2. Cấu hình biến môi trường

Sao chép và điền vào `local.settings.json`:

| Biến | Mô tả |
|------|-------|
| `ANTHROPIC_API_KEY` | API key từ console.anthropic.com |
| `SMTP_USER` | Gmail account dùng để gửi (vd: bot@gmail.com) |
| `SMTP_PASSWORD` | **Gmail App Password** (16 ký tự, không phải mật khẩu thường) |
| `REPORT_RECIPIENTS` | Danh sách email nhận, phân cách bằng dấu phẩy |
| `SEARCH_KEYWORDS` | Từ khoá tìm kiếm, phân cách bằng dấu phẩy |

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

## 🚀 Deploy lên Azure

### Tạo resources

```bash
# Login Azure
az login

# Tạo Resource Group
az group create --name rg-market-intelligence --location southeastasia

# Tạo Storage Account (bắt buộc cho Azure Functions)
az storage account create \
  --name stmarketintel \
  --resource-group rg-market-intelligence \
  --sku Standard_LRS

# Tạo Function App (Python 3.11)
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
  ANTHROPIC_API_KEY="sk-ant-..." \
  SMTP_USER="bot@gmail.com" \
  SMTP_PASSWORD="xxxx xxxx xxxx xxxx" \
  REPORT_RECIPIENTS="a@gmail.com,b@gmail.com" \
  SEARCH_KEYWORDS="Vietnam tour,Hanoi tour,Ha Long Bay" \
  MAX_ITEMS_PER_SOURCE="20"
```

> **Bảo mật hơn:** Dùng [Azure Key Vault references](https://learn.microsoft.com/azure/app-service/app-service-key-vault-references) thay vì set trực tiếp.

### Deploy code

```bash
func azure functionapp publish func-market-intelligence
```

---

## 📅 Schedule

Cron expression trong `function_app.py`:
```
0 0 */3 * *   →  00:00 UTC mỗi 3 ngày
```

Thay đổi theo nhu cầu:
- Mỗi tuần: `0 0 * * 1` (thứ Hai 00:00)
- Mỗi ngày: `0 0 * * *`

---

## 📧 Báo cáo mẫu

Email gửi đến recipients gồm:
- **Subject:** `📊 Báo Cáo Thị Trường Tour — DD/MM/YYYY`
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

## 🔧 Lưu ý kỹ thuật

- **Rate limiting:** Scraper tự động delay 1.5s giữa các keyword để tránh bị block
- **Resilience:** Mỗi scraper fail độc lập, không ảnh hưởng các nguồn khác
- **Timeout:** Azure Function timeout = 10 phút (đủ cho full pipeline)
- **Retry:** Tự retry 2 lần nếu Function crash (config trong host.json)
- **Selectors:** Website có thể thay đổi HTML structure → cần cập nhật CSS selectors định kỳ

---

## 📝 License

MIT
