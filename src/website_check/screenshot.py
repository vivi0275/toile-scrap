"""Capture de screenshot via Playwright — uniquement pour statuts incertains.

Déclenché uniquement sur : placeholder, broken, social_only.
NE PAS utiliser pour les checks de masse (50x plus lent).
"""
import asyncio
import gzip
import os
from pathlib import Path

from src.config import settings
from src.logging import get_logger

log = get_logger(__name__)

# Statuts qui justifient une capture (preuve a posteriori)
SCREENSHOT_STATUSES = frozenset({"placeholder", "broken", "social_only"})


def _storage_path(prospect_id: str, ext: str) -> Path:
    base = Path(settings.storage_local_path)
    subdir = base / ext
    subdir.mkdir(parents=True, exist_ok=True)
    return subdir / f"{prospect_id}.{ext}"


async def capture(prospect_id: str, url: str) -> dict:
    """
    Capture un screenshot PNG et le HTML brut gzippé.
    Retourne les chemins de stockage (locaux ou S3-like).
    Nécessite que playwright soit installé : `playwright install chromium`.
    """
    from playwright.async_api import async_playwright

    result: dict = {"screenshot_path": None, "raw_html_path": None}

    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            context = await browser.new_context(
                user_agent=settings.bot_user_agent,
                viewport={"width": 1280, "height": 800},
            )
            page = await context.new_page()

            try:
                await page.goto(url, timeout=15_000, wait_until="domcontentloaded")
                await asyncio.sleep(1.5)  # laisse le JS minimal se stabiliser

                # Screenshot PNG
                png_path = _storage_path(prospect_id, "png")
                await page.screenshot(path=str(png_path), full_page=False)
                result["screenshot_path"] = str(png_path)

                # HTML brut gzippé
                html = await page.content()
                html_path = _storage_path(prospect_id, "html.gz")
                html_path.write_bytes(gzip.compress(html.encode("utf-8")))
                result["raw_html_path"] = str(html_path)

                log.info("screenshot.captured", prospect_id=prospect_id, url=url)
            except Exception as exc:
                log.warning("screenshot.page_error", prospect_id=prospect_id, url=url, error=str(exc))
            finally:
                await browser.close()

    except Exception as exc:
        log.error("screenshot.browser_error", prospect_id=prospect_id, error=str(exc))

    return result


def should_capture(website_status: str) -> bool:
    return website_status in SCREENSHOT_STATUSES
