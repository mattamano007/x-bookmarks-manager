"""
Bookmark API routes.
"""

import json
from fastapi import APIRouter, HTTPException, Query, BackgroundTasks
from pydantic import BaseModel
from typing import Optional, List

from ..database import (
    get_all_bookmarks,
    get_bookmark,
    update_bookmark,
    get_tags_for_bookmark,
    add_tags_to_bookmark,
    get_research_for_bookmark,
    search_bookmarks,
    get_stats,
    get_unprocessed_bookmarks,
    get_bookmarks_needing_research,
    insert_research
)
from ..x_api import get_x_client
from ..ai_processor import get_ai_processor
from .. import database

router = APIRouter(prefix="/api/bookmarks", tags=["bookmarks"])


class UpdateBookmarkRequest(BaseModel):
    category: Optional[str] = None
    manual_notes: Optional[str] = None
    tags: Optional[List[str]] = None


class SmartSearchRequest(BaseModel):
    query: str


@router.get("")
async def list_bookmarks(
    category: Optional[str] = Query(None, description="Filter by category"),
    search: Optional[str] = Query(None, description="Search query"),
    research_status: Optional[str] = Query(None, description="Filter by research status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0)
):
    """Get all bookmarks with optional filters."""
    bookmarks = await get_all_bookmarks(
        category=category,
        search=search,
        research_status=research_status,
        limit=limit,
        offset=offset
    )

    # Enrich with tags and research
    for bookmark in bookmarks:
        bookmark["tags"] = await get_tags_for_bookmark(bookmark["id"])
        bookmark["research"] = await get_research_for_bookmark(bookmark["id"])

        # Parse JSON fields
        for field in ["media_urls", "urls", "metrics"]:
            if bookmark.get(field) and isinstance(bookmark[field], str):
                try:
                    bookmark[field] = json.loads(bookmark[field])
                except:
                    pass

    return {"bookmarks": bookmarks, "count": len(bookmarks)}


@router.get("/stats")
async def get_bookmark_stats():
    """Get dashboard statistics."""
    stats = await get_stats()
    return stats


@router.get("/search")
async def search(q: str = Query(..., min_length=1)):
    """Full-text search across bookmarks."""
    results = await search_bookmarks(q)

    for bookmark in results:
        bookmark["tags"] = await get_tags_for_bookmark(bookmark["id"])

        for field in ["media_urls", "urls", "metrics"]:
            if bookmark.get(field) and isinstance(bookmark[field], str):
                try:
                    bookmark[field] = json.loads(bookmark[field])
                except:
                    pass

    return {"results": results, "count": len(results)}


@router.post("/smart-search")
async def smart_search(request: SmartSearchRequest):
    """AI-powered natural language search."""
    bookmarks = await get_all_bookmarks(limit=500)
    processor = get_ai_processor()
    results = await processor.smart_search(request.query, bookmarks)

    for bookmark in results:
        bookmark["tags"] = await get_tags_for_bookmark(bookmark["id"])

    return {"results": results, "count": len(results)}


@router.get("/{bookmark_id}")
async def get_single_bookmark(bookmark_id: str):
    """Get a single bookmark by ID."""
    bookmark = await get_bookmark(bookmark_id)
    if not bookmark:
        raise HTTPException(status_code=404, detail="Bookmark not found")

    bookmark["tags"] = await get_tags_for_bookmark(bookmark_id)
    bookmark["research"] = await get_research_for_bookmark(bookmark_id)

    for field in ["media_urls", "urls", "metrics"]:
        if bookmark.get(field) and isinstance(bookmark[field], str):
            try:
                bookmark[field] = json.loads(bookmark[field])
            except:
                pass

    return bookmark


@router.patch("/{bookmark_id}")
async def update_single_bookmark(bookmark_id: str, request: UpdateBookmarkRequest):
    """Update a bookmark's category, notes, or tags."""
    bookmark = await get_bookmark(bookmark_id)
    if not bookmark:
        raise HTTPException(status_code=404, detail="Bookmark not found")

    updates = {}
    if request.category is not None:
        updates["category"] = request.category
    if request.manual_notes is not None:
        updates["manual_notes"] = request.manual_notes

    if updates:
        await update_bookmark(bookmark_id, updates)

    if request.tags is not None:
        await add_tags_to_bookmark(bookmark_id, request.tags)

    return {"status": "updated", "bookmark_id": bookmark_id}


@router.post("/{bookmark_id}/research")
async def trigger_research(bookmark_id: str, background_tasks: BackgroundTasks):
    """Trigger deep research for a specific bookmark."""
    bookmark = await get_bookmark(bookmark_id)
    if not bookmark:
        raise HTTPException(status_code=404, detail="Bookmark not found")

    urls = json.loads(bookmark.get("urls", "[]")) if isinstance(bookmark.get("urls"), str) else bookmark.get("urls", [])

    if not urls:
        raise HTTPException(status_code=400, detail="No URLs to research in this bookmark")

    async def do_research():
        processor = get_ai_processor()
        await update_bookmark(bookmark_id, {"research_status": "in_progress"})

        for url_data in urls:
            url = url_data.get("url") if isinstance(url_data, dict) else url_data
            research = await processor.research_url(url, bookmark.get("text", ""))

            await insert_research({
                "bookmark_id": bookmark_id,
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

        await update_bookmark(bookmark_id, {"research_status": "completed"})

    background_tasks.add_task(do_research)
    return {"status": "research_started", "bookmark_id": bookmark_id}


@router.post("/sync")
async def sync_bookmarks(background_tasks: BackgroundTasks):
    """Trigger a sync with X API to fetch new bookmarks."""
    async def do_sync():
        client = get_x_client()

        async def on_page(bookmarks, page):
            for bm in bookmarks:
                await database.insert_bookmark(bm)
            print(f"Synced page {page}: {len(bookmarks)} bookmarks")

        await client.fetch_all_bookmarks(on_page_fetched=on_page)

    background_tasks.add_task(do_sync)
    return {"status": "sync_started"}


@router.post("/process")
async def process_bookmarks(background_tasks: BackgroundTasks, limit: int = Query(50, ge=1, le=200)):
    """Process unprocessed bookmarks with AI categorization."""
    async def do_process():
        processor = get_ai_processor()
        bookmarks = await get_unprocessed_bookmarks(limit=limit)

        async def on_progress(current, total, result):
            print(f"Processed {current}/{total}: {result.get('category')}")

        results = await processor.batch_categorize(bookmarks, on_progress=on_progress)

        for result in results:
            bookmark_id = result.get("bookmark_id")
            if bookmark_id:
                await update_bookmark(bookmark_id, {
                    "category": result.get("category", "other"),
                    "ai_summary": result.get("summary", ""),
                    "is_processed": 1
                })
                if result.get("tags"):
                    await add_tags_to_bookmark(bookmark_id, result["tags"])

    background_tasks.add_task(do_process)
    return {"status": "processing_started"}


@router.post("/research-all")
async def research_all_bookmarks(background_tasks: BackgroundTasks, limit: int = Query(20, ge=1, le=50)):
    """Research all bookmarks with URLs that need research."""
    async def do_research():
        processor = get_ai_processor()
        bookmarks = await get_bookmarks_needing_research(limit=limit)

        for bookmark in bookmarks:
            await update_bookmark(bookmark["id"], {"research_status": "in_progress"})

            urls = json.loads(bookmark.get("urls", "[]")) if isinstance(bookmark.get("urls"), str) else bookmark.get("urls", [])

            for url_data in urls:
                url = url_data.get("url") if isinstance(url_data, dict) else url_data

                try:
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
                except Exception as e:
                    print(f"Error researching {url}: {e}")

            await update_bookmark(bookmark["id"], {"research_status": "completed"})

    background_tasks.add_task(do_research)
    return {"status": "research_started"}
