"""
scraper.py — Async Playwright scraper for Immoweb Belgium.

Strategy:
  1. Paginate through search results to collect listing URLs.
  2. Visit each listing detail page and extract window.classified JSON.
  3. Save results incrementally to avoid data loss on failure.

Usage:
  from scraper import ImmowScraper
  import asyncio

  async def main():
      async with ImmowScraper(max_pages=50) as s:
          records = await s.run()
"""

import asyncio
import logging
import random
import time
from pathlib import Path

from playwright.async_api import async_playwright, Browser, BrowserContext, Page, TimeoutError as PWTimeout

from parser import extract_classified, parse_listing

_logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------- #
# Search URL templates
# --------------------------------------------------------------------------- #
_SEARCH_TEMPLATES = [
    # Houses for sale
    "https://www.immoweb.be/en/search/house/for-sale?countries=BE&page={page}&orderBy=relevance",
    # Apartments for sale
    "https://www.immoweb.be/en/search/apartment/for-sale?countries=BE&page={page}&orderBy=relevance",
]

_LISTING_RE = r"https://www\.immoweb\.be/en/classified/\w+/for-sale/"

# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

async def _random_delay(lo: float = 1.5, hi: float = 3.5) -> None:
    await asyncio.sleep(random.uniform(lo, hi))


async def _get_listing_urls(page: Page, url: str) -> list[str]:
    """Return all listing detail URLs found on a search results page."""
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        await _random_delay()
        links = await page.eval_on_selector_all(
            "a[href*='/en/classified/']",
            "els => els.map(e => e.href)"
        )
        # Deduplicate and filter to detail pages only
        seen = set()
        result = []
        for href in links:
            # Keep only detail URLs (contain numeric ID at end)
            if "/for-sale/" in href and href not in seen:
                seen.add(href)
                result.append(href)
        return result
    except PWTimeout:
        _logger.warning("Timeout loading search page: %s", url)
        return []


async def _scrape_listing(page: Page, url: str) -> dict | None:
    """Visit a single listing detail page and return its parsed record."""
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        await _random_delay(0.8, 2.0)
        html = await page.content()
        classified = extract_classified(html)
        if classified is None:
            _logger.debug("No window.classified at %s", url)
            return None
        return parse_listing(classified)
    except PWTimeout:
        _logger.warning("Timeout loading listing: %s", url)
        return None
    except Exception as e:
        _logger.warning("Error scraping %s: %s", url, e)
        return None


# --------------------------------------------------------------------------- #
# Main scraper class
# --------------------------------------------------------------------------- #

class ImmowScraper:
    """
    Async Playwright scraper for Immoweb listings.

    Parameters
    ----------
    max_pages : int
        Number of search result pages to process per property type.
        1 page ≈ 30 listings. 200 pages ≈ 6 000 listings per type.
    output_path : str | Path
        Where to write incremental CSV output.
    headless : bool
        Run browser in headless mode (default True).
    concurrency : int
        Number of parallel listing pages to scrape simultaneously.
    """

    def __init__(
        self,
        max_pages: int = 200,
        output_path: str | Path = "data/raw_listings.csv",
        headless: bool = True,
        concurrency: int = 3,
    ):
        self.max_pages = max_pages
        self.output_path = Path(output_path)
        self.headless = headless
        self.concurrency = concurrency
        self._pw = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None

    async def __aenter__(self):
        self._pw = await async_playwright().start()
        self._browser = await self._pw.chromium.launch(headless=self.headless)
        self._context = await self._browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="en-US",
            viewport={"width": 1280, "height": 800},
        )
        # Block images and fonts to speed up loading
        await self._context.route(
            "**/*.{png,jpg,jpeg,gif,svg,woff,woff2,ttf,otf}",
            lambda route: route.abort()
        )
        return self

    async def __aexit__(self, *_):
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._pw:
            await self._pw.stop()

    # ------------------------------------------------------------------ #

    async def _collect_urls(self) -> list[str]:
        """Paginate through all search templates and return unique listing URLs."""
        all_urls: list[str] = []
        page = await self._context.new_page()

        for template in _SEARCH_TEMPLATES:
            prop_type = "house" if "house" in template else "apartment"
            _logger.info("Collecting URLs — %s (max %d pages)", prop_type, self.max_pages)

            for page_num in range(1, self.max_pages + 1):
                url = template.format(page=page_num)
                urls = await _get_listing_urls(page, url)
                if not urls:
                    _logger.info("  No more results at page %d, stopping.", page_num)
                    break
                all_urls.extend(urls)
                _logger.info("  Page %d → %d URLs (total so far: %d)", page_num, len(urls), len(all_urls))

        await page.close()
        # Deduplicate across types
        return list(dict.fromkeys(all_urls))

    async def _scrape_all(self, urls: list[str]) -> list[dict]:
        """Scrape all listing URLs with bounded concurrency."""
        records: list[dict] = []
        sem = asyncio.Semaphore(self.concurrency)
        pages = [await self._context.new_page() for _ in range(self.concurrency)]
        page_pool = asyncio.Queue()
        for p in pages:
            await page_pool.put(p)

        save_every = 100  # persist to disk every N records
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

        async def worker(url: str, idx: int):
            async with sem:
                pg = await page_pool.get()
                try:
                    rec = await _scrape_listing(pg, url)
                    if rec:
                        records.append(rec)
                        if len(records) % save_every == 0:
                            _save_csv(records, self.output_path)
                            _logger.info("  [%d/%d] saved %d records", idx + 1, len(urls), len(records))
                finally:
                    await page_pool.put(pg)

        tasks = [asyncio.create_task(worker(u, i)) for i, u in enumerate(urls)]
        await asyncio.gather(*tasks)

        # Close pooled pages
        while not page_pool.empty():
            pg = await page_pool.get()
            await pg.close()

        return records

    async def run(self) -> list[dict]:
        """Full pipeline: collect URLs → scrape → save."""
        _logger.info("Starting Immoweb scrape (max_pages=%d per type)", self.max_pages)
        t0 = time.time()

        urls = await self._collect_urls()
        _logger.info("Collected %d unique listing URLs", len(urls))

        records = await self._scrape_all(urls)

        # Final save
        _save_csv(records, self.output_path)
        elapsed = time.time() - t0
        _logger.info(
            "Done — %d records saved to %s (%.0fs)",
            len(records), self.output_path, elapsed
        )
        return records


# --------------------------------------------------------------------------- #
# CSV helper
# --------------------------------------------------------------------------- #

def _save_csv(records: list[dict], path: Path) -> None:
    import pandas as pd
    if not records:
        return
    df = pd.DataFrame(records)
    df.to_csv(path, index=False)
