"""
X Bookmarks Manager - Main FastAPI Application
"""

import os
from contextlib import asynccontextmanager
from typing import Optional
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Cookie
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse
from pathlib import Path

from .database import init_db
from .routes import bookmarks, categories, auth, settings, login

# Load environment variables
load_dotenv()

# Paths
BASE_DIR = Path(__file__).parent.parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    # Startup
    print("Initializing database...")
    await init_db()
    print("X Bookmarks Manager is ready!")
    yield
    # Shutdown
    print("Shutting down...")


# Create FastAPI app
app = FastAPI(
    title="X Bookmarks Manager",
    description="Manage, categorize, and research your X/Twitter bookmarks with AI",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Templates
templates = Jinja2Templates(directory=TEMPLATES_DIR)

# Include routers
app.include_router(login.router)
app.include_router(auth.router)
app.include_router(bookmarks.router)
app.include_router(categories.router)
app.include_router(settings.router)


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, session_token: Optional[str] = Cookie(None)):
    """Serve the login page."""
    # If already logged in, redirect to dashboard
    if session_token and login.is_valid_session(session_token):
        return RedirectResponse(url="/", status_code=302)
    return templates.TemplateResponse("login.html", {"request": request})


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request, session_token: Optional[str] = Cookie(None)):
    """Serve the main dashboard."""
    # Check if user is authenticated
    if not session_token or not login.is_valid_session(session_token):
        return RedirectResponse(url="/login", status_code=302)
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "x-bookmarks-manager"}


# API documentation customization
@app.get("/api")
async def api_info():
    """API information."""
    return {
        "name": "X Bookmarks Manager API",
        "version": "1.0.0",
        "endpoints": {
            "auth": {
                "GET /api/auth/login": "Start OAuth flow",
                "GET /api/auth/callback": "OAuth callback",
                "GET /api/auth/status": "Check auth status",
                "POST /api/auth/refresh": "Refresh tokens"
            },
            "bookmarks": {
                "GET /api/bookmarks": "List all bookmarks",
                "GET /api/bookmarks/{id}": "Get single bookmark",
                "PATCH /api/bookmarks/{id}": "Update bookmark",
                "GET /api/bookmarks/stats": "Get statistics",
                "GET /api/bookmarks/search": "Full-text search",
                "POST /api/bookmarks/smart-search": "AI-powered search",
                "POST /api/bookmarks/sync": "Sync from X",
                "POST /api/bookmarks/process": "AI categorization",
                "POST /api/bookmarks/research-all": "Research URLs",
                "POST /api/bookmarks/{id}/research": "Research specific bookmark"
            },
            "categories": {
                "GET /api/categories": "List all categories"
            }
        }
    }
