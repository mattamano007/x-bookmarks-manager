"""
Database setup and models for X Bookmarks Manager.
Uses SQLite with full-text search capabilities.
"""

import aiosqlite
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

DATABASE_PATH = Path(__file__).parent.parent / "bookmarks.db"


async def get_db():
    """Get database connection."""
    db = await aiosqlite.connect(DATABASE_PATH)
    db.row_factory = aiosqlite.Row
    return db


async def init_db():
    """Initialize the database with all required tables."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        # Bookmarks table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS bookmarks (
                id TEXT PRIMARY KEY,
                tweet_id TEXT UNIQUE NOT NULL,
                text TEXT NOT NULL,
                author_id TEXT,
                author_username TEXT,
                author_name TEXT,
                tweet_url TEXT,
                created_at TEXT,
                bookmarked_at TEXT DEFAULT CURRENT_TIMESTAMP,
                media_urls TEXT,  -- JSON array
                urls TEXT,  -- JSON array of URLs in tweet
                metrics TEXT,  -- JSON object with like_count, retweet_count, etc.
                raw_data TEXT,  -- Full raw API response
                category TEXT DEFAULT 'uncategorized',
                subcategory TEXT,
                ai_summary TEXT,
                manual_notes TEXT,
                is_processed INTEGER DEFAULT 0,
                research_status TEXT DEFAULT 'pending',  -- pending, in_progress, completed, skipped
                last_updated TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Categories table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                description TEXT,
                color TEXT DEFAULT '#3b82f6',
                icon TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Tags table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS tags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Bookmark-Tags junction table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS bookmark_tags (
                bookmark_id TEXT,
                tag_id INTEGER,
                PRIMARY KEY (bookmark_id, tag_id),
                FOREIGN KEY (bookmark_id) REFERENCES bookmarks(id) ON DELETE CASCADE,
                FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
            )
        """)

        # Research findings table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS research (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bookmark_id TEXT NOT NULL,
                url TEXT NOT NULL,
                domain TEXT,
                company_name TEXT,
                description TEXT,
                pricing TEXT,
                key_features TEXT,  -- JSON array
                use_cases TEXT,  -- JSON array
                competitors TEXT,  -- JSON array
                target_audience TEXT,
                founded_year TEXT,
                funding_info TEXT,
                social_links TEXT,  -- JSON object
                ai_analysis TEXT,
                raw_research TEXT,
                researched_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (bookmark_id) REFERENCES bookmarks(id) ON DELETE CASCADE
            )
        """)

        # Full-text search virtual table for bookmarks
        await db.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS bookmarks_fts USING fts5(
                tweet_id,
                text,
                author_username,
                author_name,
                category,
                ai_summary,
                manual_notes,
                content='bookmarks',
                content_rowid='rowid'
            )
        """)

        # Full-text search virtual table for research
        await db.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS research_fts USING fts5(
                company_name,
                description,
                key_features,
                use_cases,
                ai_analysis,
                content='research',
                content_rowid='rowid'
            )
        """)

        # Triggers to keep FTS in sync
        await db.execute("""
            CREATE TRIGGER IF NOT EXISTS bookmarks_ai AFTER INSERT ON bookmarks BEGIN
                INSERT INTO bookmarks_fts(rowid, tweet_id, text, author_username, author_name, category, ai_summary, manual_notes)
                VALUES (NEW.rowid, NEW.tweet_id, NEW.text, NEW.author_username, NEW.author_name, NEW.category, NEW.ai_summary, NEW.manual_notes);
            END
        """)

        await db.execute("""
            CREATE TRIGGER IF NOT EXISTS bookmarks_ad AFTER DELETE ON bookmarks BEGIN
                INSERT INTO bookmarks_fts(bookmarks_fts, rowid, tweet_id, text, author_username, author_name, category, ai_summary, manual_notes)
                VALUES ('delete', OLD.rowid, OLD.tweet_id, OLD.text, OLD.author_username, OLD.author_name, OLD.category, OLD.ai_summary, OLD.manual_notes);
            END
        """)

        await db.execute("""
            CREATE TRIGGER IF NOT EXISTS bookmarks_au AFTER UPDATE ON bookmarks BEGIN
                INSERT INTO bookmarks_fts(bookmarks_fts, rowid, tweet_id, text, author_username, author_name, category, ai_summary, manual_notes)
                VALUES ('delete', OLD.rowid, OLD.tweet_id, OLD.text, OLD.author_username, OLD.author_name, OLD.category, OLD.ai_summary, OLD.manual_notes);
                INSERT INTO bookmarks_fts(rowid, tweet_id, text, author_username, author_name, category, ai_summary, manual_notes)
                VALUES (NEW.rowid, NEW.tweet_id, NEW.text, NEW.author_username, NEW.author_name, NEW.category, NEW.ai_summary, NEW.manual_notes);
            END
        """)

        # Insert default categories
        default_categories = [
            ('marketing_tools', 'Marketing Tools & Software', '#ef4444', 'megaphone'),
            ('business_insights', 'Business Insights & Strategy', '#f59e0b', 'lightbulb'),
            ('technical_resources', 'Technical Resources & Tutorials', '#10b981', 'code'),
            ('industry_news', 'Industry News & Trends', '#6366f1', 'newspaper'),
            ('ai_ml', 'AI & Machine Learning', '#8b5cf6', 'brain'),
            ('productivity', 'Productivity & Tools', '#ec4899', 'rocket'),
            ('design', 'Design & UI/UX', '#14b8a6', 'palette'),
            ('startup', 'Startups & Entrepreneurship', '#f97316', 'building'),
            ('other', 'Other / Miscellaneous', '#6b7280', 'folder'),
        ]

        for name, desc, color, icon in default_categories:
            await db.execute(
                "INSERT OR IGNORE INTO categories (name, description, color, icon) VALUES (?, ?, ?, ?)",
                (name, desc, color, icon)
            )

        # Settings table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Create indexes for better performance
        await db.execute("CREATE INDEX IF NOT EXISTS idx_bookmarks_category ON bookmarks(category)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_bookmarks_created ON bookmarks(created_at)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_bookmarks_research_status ON bookmarks(research_status)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_research_bookmark ON research(bookmark_id)")

        await db.commit()
        print("Database initialized successfully!")


# Bookmark CRUD operations
async def insert_bookmark(bookmark_data: Dict[str, Any]) -> bool:
    """Insert a new bookmark into the database."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        try:
            await db.execute("""
                INSERT OR REPLACE INTO bookmarks
                (id, tweet_id, text, author_id, author_username, author_name,
                 tweet_url, created_at, media_urls, urls, metrics, raw_data)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                bookmark_data['id'],
                bookmark_data['tweet_id'],
                bookmark_data['text'],
                bookmark_data.get('author_id'),
                bookmark_data.get('author_username'),
                bookmark_data.get('author_name'),
                bookmark_data.get('tweet_url'),
                bookmark_data.get('created_at'),
                json.dumps(bookmark_data.get('media_urls', [])),
                json.dumps(bookmark_data.get('urls', [])),
                json.dumps(bookmark_data.get('metrics', {})),
                json.dumps(bookmark_data.get('raw_data', {}))
            ))
            await db.commit()
            return True
        except Exception as e:
            print(f"Error inserting bookmark: {e}")
            return False


async def get_bookmark(bookmark_id: str) -> Optional[Dict[str, Any]]:
    """Get a single bookmark by ID."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM bookmarks WHERE id = ?", (bookmark_id,)
        )
        row = await cursor.fetchone()
        if row:
            return dict(row)
        return None


async def get_all_bookmarks(
    category: Optional[str] = None,
    search: Optional[str] = None,
    research_status: Optional[str] = None,
    limit: int = 100,
    offset: int = 0
) -> List[Dict[str, Any]]:
    """Get all bookmarks with optional filters."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row

        query = "SELECT * FROM bookmarks WHERE 1=1"
        params = []

        if category and category != 'all':
            query += " AND category = ?"
            params.append(category)

        if research_status:
            query += " AND research_status = ?"
            params.append(research_status)

        if search:
            # Use FTS for search
            query = """
                SELECT b.* FROM bookmarks b
                JOIN bookmarks_fts fts ON b.rowid = fts.rowid
                WHERE bookmarks_fts MATCH ?
            """
            params = [search]
            if category and category != 'all':
                query += " AND b.category = ?"
                params.append(category)

        query += " ORDER BY bookmarked_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


async def update_bookmark(bookmark_id: str, updates: Dict[str, Any]) -> bool:
    """Update a bookmark's fields."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        try:
            set_clause = ", ".join([f"{k} = ?" for k in updates.keys()])
            values = list(updates.values()) + [bookmark_id]
            await db.execute(
                f"UPDATE bookmarks SET {set_clause}, last_updated = CURRENT_TIMESTAMP WHERE id = ?",
                values
            )
            await db.commit()
            return True
        except Exception as e:
            print(f"Error updating bookmark: {e}")
            return False


async def get_unprocessed_bookmarks(limit: int = 50) -> List[Dict[str, Any]]:
    """Get bookmarks that haven't been categorized yet."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM bookmarks WHERE is_processed = 0 LIMIT ?",
            (limit,)
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


async def get_bookmarks_needing_research(limit: int = 20) -> List[Dict[str, Any]]:
    """Get bookmarks with URLs that need research."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("""
            SELECT * FROM bookmarks
            WHERE research_status = 'pending'
            AND urls IS NOT NULL
            AND urls != '[]'
            LIMIT ?
        """, (limit,))
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


# Research CRUD operations
async def insert_research(research_data: Dict[str, Any]) -> bool:
    """Insert research findings for a bookmark."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        try:
            await db.execute("""
                INSERT INTO research
                (bookmark_id, url, domain, company_name, description, pricing,
                 key_features, use_cases, competitors, target_audience,
                 founded_year, funding_info, social_links, ai_analysis, raw_research)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                research_data['bookmark_id'],
                research_data['url'],
                research_data.get('domain'),
                research_data.get('company_name'),
                research_data.get('description'),
                research_data.get('pricing'),
                json.dumps(research_data.get('key_features', [])),
                json.dumps(research_data.get('use_cases', [])),
                json.dumps(research_data.get('competitors', [])),
                research_data.get('target_audience'),
                research_data.get('founded_year'),
                research_data.get('funding_info'),
                json.dumps(research_data.get('social_links', {})),
                research_data.get('ai_analysis'),
                json.dumps(research_data.get('raw_research', {}))
            ))
            await db.commit()
            return True
        except Exception as e:
            print(f"Error inserting research: {e}")
            return False


async def get_research_for_bookmark(bookmark_id: str) -> List[Dict[str, Any]]:
    """Get all research findings for a bookmark."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM research WHERE bookmark_id = ?",
            (bookmark_id,)
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


# Tag operations
async def add_tag(tag_name: str) -> int:
    """Add a new tag and return its ID."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute(
            "INSERT OR IGNORE INTO tags (name) VALUES (?)",
            (tag_name.lower(),)
        )
        await db.commit()

        cursor = await db.execute(
            "SELECT id FROM tags WHERE name = ?",
            (tag_name.lower(),)
        )
        row = await cursor.fetchone()
        return row[0] if row else None


async def add_tags_to_bookmark(bookmark_id: str, tags: List[str]) -> bool:
    """Associate tags with a bookmark."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        try:
            for tag in tags:
                tag_id = await add_tag(tag)
                if tag_id:
                    await db.execute(
                        "INSERT OR IGNORE INTO bookmark_tags (bookmark_id, tag_id) VALUES (?, ?)",
                        (bookmark_id, tag_id)
                    )
            await db.commit()
            return True
        except Exception as e:
            print(f"Error adding tags: {e}")
            return False


async def get_tags_for_bookmark(bookmark_id: str) -> List[str]:
    """Get all tags for a bookmark."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute("""
            SELECT t.name FROM tags t
            JOIN bookmark_tags bt ON t.id = bt.tag_id
            WHERE bt.bookmark_id = ?
        """, (bookmark_id,))
        rows = await cursor.fetchall()
        return [row[0] for row in rows]


# Category operations
async def get_all_categories() -> List[Dict[str, Any]]:
    """Get all categories with bookmark counts."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("""
            SELECT c.*, COUNT(b.id) as bookmark_count
            FROM categories c
            LEFT JOIN bookmarks b ON c.name = b.category
            GROUP BY c.id
            ORDER BY bookmark_count DESC
        """)
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


# Statistics
async def get_stats() -> Dict[str, Any]:
    """Get dashboard statistics."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        stats = {}

        # Total bookmarks
        cursor = await db.execute("SELECT COUNT(*) FROM bookmarks")
        stats['total_bookmarks'] = (await cursor.fetchone())[0]

        # Processed bookmarks
        cursor = await db.execute("SELECT COUNT(*) FROM bookmarks WHERE is_processed = 1")
        stats['processed_bookmarks'] = (await cursor.fetchone())[0]

        # Research completed
        cursor = await db.execute("SELECT COUNT(*) FROM bookmarks WHERE research_status = 'completed'")
        stats['researched_bookmarks'] = (await cursor.fetchone())[0]

        # Category breakdown
        cursor = await db.execute("""
            SELECT category, COUNT(*) as count FROM bookmarks
            GROUP BY category ORDER BY count DESC
        """)
        stats['category_breakdown'] = [
            {'category': row[0], 'count': row[1]}
            for row in await cursor.fetchall()
        ]

        return stats


async def search_bookmarks(query: str, limit: int = 50) -> List[Dict[str, Any]]:
    """Full-text search across bookmarks and research."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row

        # Search bookmarks
        cursor = await db.execute("""
            SELECT b.*,
                   highlight(bookmarks_fts, 1, '<mark>', '</mark>') as highlighted_text
            FROM bookmarks b
            JOIN bookmarks_fts ON b.rowid = bookmarks_fts.rowid
            WHERE bookmarks_fts MATCH ?
            ORDER BY rank
            LIMIT ?
        """, (query, limit))

        results = [dict(row) for row in await cursor.fetchall()]
        return results
