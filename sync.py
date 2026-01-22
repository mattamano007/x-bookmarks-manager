#!/usr/bin/env python3
"""
CLI script for syncing X bookmarks.
Can be run manually or via cron for periodic syncing.

Usage:
    python sync.py              # Sync bookmarks only
    python sync.py --process    # Sync and categorize
    python sync.py --research   # Sync, categorize, and research
    python sync.py --full       # Full pipeline
"""

import asyncio
import argparse
import sys
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

from app.database import init_db, insert_bookmark, get_unprocessed_bookmarks, get_bookmarks_needing_research, update_bookmark, insert_research, add_tags_to_bookmark
from app.x_api import get_x_client
from app.ai_processor import get_ai_processor
import json


async def sync_bookmarks():
    """Fetch all bookmarks from X API."""
    print(f"\n[{datetime.now()}] Starting bookmark sync...")

    client = get_x_client()
    total = 0

    async def on_page(bookmarks, page):
        nonlocal total
        for bm in bookmarks:
            await insert_bookmark(bm)
            total += 1
        print(f"  Page {page}: Synced {len(bookmarks)} bookmarks (Total: {total})")

    try:
        await client.fetch_all_bookmarks(on_page_fetched=on_page)
        print(f"Sync complete! Total bookmarks: {total}")
        return total
    except Exception as e:
        print(f"Error syncing bookmarks: {e}")
        return 0


async def process_bookmarks(limit: int = 100):
    """Categorize bookmarks with AI."""
    print(f"\n[{datetime.now()}] Starting AI categorization...")

    processor = get_ai_processor()
    bookmarks = await get_unprocessed_bookmarks(limit=limit)

    if not bookmarks:
        print("No unprocessed bookmarks found.")
        return 0

    print(f"Processing {len(bookmarks)} bookmarks...")

    processed = 0
    for i, bookmark in enumerate(bookmarks):
        try:
            urls = json.loads(bookmark.get("urls", "[]")) if isinstance(bookmark.get("urls"), str) else bookmark.get("urls", [])

            result = await processor.categorize_tweet(
                tweet_text=bookmark.get("text", ""),
                urls=urls
            )

            await update_bookmark(bookmark["id"], {
                "category": result.get("category", "other"),
                "ai_summary": result.get("summary", ""),
                "is_processed": 1
            })

            if result.get("tags"):
                await add_tags_to_bookmark(bookmark["id"], result["tags"])

            processed += 1
            print(f"  [{i+1}/{len(bookmarks)}] {result.get('category')}: {bookmark['text'][:50]}...")

            await asyncio.sleep(0.5)  # Rate limiting

        except Exception as e:
            print(f"  Error processing bookmark {bookmark['id']}: {e}")

    print(f"Categorization complete! Processed: {processed}")
    return processed


async def research_bookmarks(limit: int = 20):
    """Research URLs in bookmarks."""
    print(f"\n[{datetime.now()}] Starting URL research...")

    processor = get_ai_processor()
    bookmarks = await get_bookmarks_needing_research(limit=limit)

    if not bookmarks:
        print("No bookmarks needing research found.")
        return 0

    print(f"Researching {len(bookmarks)} bookmarks with URLs...")

    researched = 0
    for i, bookmark in enumerate(bookmarks):
        urls = json.loads(bookmark.get("urls", "[]")) if isinstance(bookmark.get("urls"), str) else bookmark.get("urls", [])

        await update_bookmark(bookmark["id"], {"research_status": "in_progress"})

        for url_data in urls:
            url = url_data.get("url") if isinstance(url_data, dict) else url_data

            try:
                print(f"  [{i+1}/{len(bookmarks)}] Researching: {url[:50]}...")

                research = await processor.research_url(url, bookmark.get("text", ""))

                await insert_research({
                    "bookmark_id": bookmark["id"],
                    "url": url,
                    "domain": url.split("/")[2] if "/" in url else url,
                    "company_name": research.get("company_name"),
                    "description": research.get("description"),
                    "pricing": research.get("pricing"),
                    "key_features": research.get("key_features", []),
                    "use_cases": research.get("use_cases", []),
                    "competitors": research.get("competitors", []),
                    "target_audience": research.get("target_audience"),
                    "ai_analysis": research.get("verdict"),
                    "raw_research": research
                })

                researched += 1
                await asyncio.sleep(1)  # Rate limiting

            except Exception as e:
                print(f"    Error researching {url}: {e}")

        await update_bookmark(bookmark["id"], {"research_status": "completed"})

    print(f"Research complete! URLs researched: {researched}")
    return researched


async def main():
    parser = argparse.ArgumentParser(description="X Bookmarks Manager CLI")
    parser.add_argument("--sync", action="store_true", help="Sync bookmarks from X")
    parser.add_argument("--process", action="store_true", help="AI categorize bookmarks")
    parser.add_argument("--research", action="store_true", help="Research URLs")
    parser.add_argument("--full", action="store_true", help="Run full pipeline")
    parser.add_argument("--limit", type=int, default=100, help="Limit for processing/research")

    args = parser.parse_args()

    # If no args specified, just sync
    if not any([args.sync, args.process, args.research, args.full]):
        args.sync = True

    # Initialize database
    await init_db()

    # Run requested operations
    if args.full or args.sync:
        await sync_bookmarks()

    if args.full or args.process:
        await process_bookmarks(limit=args.limit)

    if args.full or args.research:
        await research_bookmarks(limit=args.limit)

    print(f"\n[{datetime.now()}] All operations complete!")


if __name__ == "__main__":
    asyncio.run(main())
