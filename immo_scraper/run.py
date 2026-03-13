"""
run.py — CLI entrypoint for the Immoweb scraper.

Usage examples:
  # Quick test (5 pages ≈ 150 listings)
  python run.py --pages 5 --output ../data/raw_listings.csv

  # Full scrape (200 pages ≈ 12 000 listings)
  python run.py --pages 200 --output ../data/raw_listings.csv

  # Visible browser (useful for debugging / CAPTCHA solving)
  python run.py --pages 5 --no-headless

After scraping, run geo enrichment:
  python run.py --enrich-only --output ../data/raw_listings.csv
"""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

# Make sure imports work when run from this directory
sys.path.insert(0, str(Path(__file__).parent))

from scraper import ImmowScraper
from geo_enricher import enrich

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
_logger = logging.getLogger("run")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Immoweb scraper CLI")
    p.add_argument("--pages", type=int, default=50,
                   help="Pages per property type to scrape (default 50, ~1500 listings)")
    p.add_argument("--output", type=str, default="../data/raw_listings.csv",
                   help="Output CSV path")
    p.add_argument("--no-headless", action="store_true",
                   help="Show browser window (default: headless)")
    p.add_argument("--concurrency", type=int, default=3,
                   help="Parallel listing pages (default 3)")
    p.add_argument("--enrich-only", action="store_true",
                   help="Skip scraping, only run geo enrichment on existing CSV")
    return p.parse_args()


async def scrape(args: argparse.Namespace) -> None:
    async with ImmowScraper(
        max_pages=args.pages,
        output_path=args.output,
        headless=not args.no_headless,
        concurrency=args.concurrency,
    ) as s:
        records = await s.run()
    _logger.info("Scraped %d records total.", len(records))


def run_enrich(path: str) -> None:
    import pandas as pd
    p = Path(path)
    if not p.exists():
        _logger.error("File not found: %s", p)
        sys.exit(1)
    df = pd.read_csv(p)
    _logger.info("Enriching %d records ...", len(df))
    df = enrich(df)
    out = p.parent / (p.stem + "_enriched.csv")
    df.to_csv(out, index=False)
    _logger.info("Enriched CSV saved to %s", out)


def main() -> None:
    args = parse_args()

    if args.enrich_only:
        run_enrich(args.output)
        return

    # Run async scraper
    asyncio.run(scrape(args))

    # Automatically enrich after scraping
    _logger.info("Running geo enrichment ...")
    run_enrich(args.output)


if __name__ == "__main__":
    main()
