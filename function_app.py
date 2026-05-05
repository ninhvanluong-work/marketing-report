"""
Market Intelligence Azure Function
Thu thập, phân tích và báo cáo thị trường từ Klook, GetYourGuide, Viator
Chạy định kỳ mỗi 3 ngày (cron: 0 0 */3 * *)
"""

import azure.functions as func
import logging
import asyncio
from datetime import datetime

from scrapers.klook import KlookScraper
from scrapers.getyourguide import GetYourGuideScraper
from scrapers.viator import ViatorScraper
from analyzer.claude_analyzer import ClaudeAnalyzer
from analyzer.gemini_analyzer import GeminiAnalyzer
from reporter.report_builder import ReportBuilder
from reporter.email_sender import EmailSender
from utils.config import Config

app = func.FunctionApp()

logger = logging.getLogger(__name__)


@app.timer_trigger(
    schedule="0 0 */3 * *",       # Mỗi 3 ngày lúc 00:00 UTC
    arg_name="timer",
    run_on_startup=False,
    use_monitor=True,
)
def market_intelligence_timer(timer: func.TimerRequest) -> None:
    """Timer trigger chạy mỗi 3 ngày."""
    if timer.past_due:
        logger.warning("Timer is past due — running anyway.")

    logger.info(f"Market Intelligence job started at {datetime.utcnow().isoformat()}")

    try:
        asyncio.run(run_pipeline())
        logger.info("Market Intelligence job completed successfully.")
    except Exception as exc:
        logger.exception(f"Pipeline failed: {exc}")
        raise


async def run_pipeline() -> None:
    """Toàn bộ pipeline: scrape → analyze → report → send."""
    config = Config()

    # 1. Thu thập dữ liệu song song từ 3 nguồn
    logger.info("Step 1/4 — Scraping data from sources...")
    scraper_results = await _scrape_all(config)

    # 2. Phân tích bằng AI đã chọn
    if config.ai_provider == "gemini":
        logger.info("Step 2/4 — Analyzing with Gemini AI...")
        analyzer = GeminiAnalyzer(api_key=config.gemini_api_key, model=config.gemini_model)
    else:
        logger.info("Step 2/4 — Analyzing with Claude AI...")
        analyzer = ClaudeAnalyzer(api_key=config.anthropic_api_key, model=config.claude_model)
    analysis = await analyzer.analyze(scraper_results)

    # 3. Xây dựng báo cáo Markdown
    logger.info("Step 3/4 — Building report...")
    builder = ReportBuilder()
    report_md = builder.build(
        raw_data=scraper_results,
        analysis=analysis,
        generated_at=datetime.utcnow(),
    )

    # 4. Gửi email
    logger.info("Step 4/4 — Sending email report...")
    sender = EmailSender(config=config)
    await sender.send(
        recipients=config.recipients,
        report_markdown=report_md,
        generated_at=datetime.utcnow(),
    )

    logger.info("Pipeline done.")


async def _scrape_all(config: Config) -> dict:
    """Chạy các scraper song song để tiết kiệm thời gian."""
    scrapers = {
        "klook": KlookScraper(config),
        "getyourguide": GetYourGuideScraper(config),
        "viator": ViatorScraper(config),
    }

    tasks = {
        name: asyncio.create_task(s.scrape())
        for name, s in scrapers.items()
    }

    results = {}
    for name, task in tasks.items():
        try:
            results[name] = await task
            logger.info(f"  ✓ {name}: {len(results[name])} items collected")
        except Exception as exc:
            logger.error(f"  ✗ {name} scraper failed: {exc}")
            results[name] = []

    return results
