#!/usr/bin/env python3
"""
Run the X Bookmarks Manager server.
"""

import os
import uvicorn
from dotenv import load_dotenv

load_dotenv()

if __name__ == "__main__":
    # Use 0.0.0.0 for cloud deployment, 127.0.0.1 for local
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    is_production = os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("RENDER")

    print(f"""
╔══════════════════════════════════════════════════════════════╗
║            X BOOKMARKS MANAGER                               ║
║══════════════════════════════════════════════════════════════║
║                                                              ║
║  Dashboard: http://{host}:{port}                            ║
║  API Docs:  http://{host}:{port}/docs                       ║
║                                                              ║
║  Quick Start:                                                ║
║  1. Set up your .env file with API credentials               ║
║  2. Visit the dashboard                                      ║
║  3. Click "Connect X Account" if not authenticated           ║
║  4. Click "Sync Bookmarks" to fetch your bookmarks           ║
║  5. Click "AI Categorize" to auto-categorize                 ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
    """)

    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=not is_production
    )
