"""
Settings routes for API credentials management.
"""

import os
import httpx
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import aiosqlite

from ..database import DATABASE_PATH

router = APIRouter(prefix="/api/settings", tags=["settings"])

# Path to .env file
ENV_PATH = Path(__file__).parent.parent.parent / ".env"

# Settings keys
SETTINGS_KEYS = [
    "X_CLIENT_ID",
    "X_CLIENT_SECRET",
    "X_BEARER_TOKEN",
    "X_ACCESS_TOKEN",
    "OPENAI_API_KEY"
]


class SettingsUpdate(BaseModel):
    """Request model for updating settings."""
    X_CLIENT_ID: Optional[str] = None
    X_CLIENT_SECRET: Optional[str] = None
    X_BEARER_TOKEN: Optional[str] = None
    X_ACCESS_TOKEN: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None


class TestCredentials(BaseModel):
    """Request model for testing credentials."""
    X_BEARER_TOKEN: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None


def mask_value(value: str) -> str:
    """Mask sensitive value, showing only last 4 characters."""
    if not value or len(value) <= 4:
        return "****"
    return "****" + value[-4:]


async def get_setting(key: str) -> Optional[str]:
    """Get a setting from the database."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        )
        row = await cursor.fetchone()
        return row[0] if row else None


async def get_credential(key: str) -> Optional[str]:
    """Get credential from database first, then fall back to environment."""
    db_value = await get_setting(key)
    if db_value:
        return db_value
    return os.getenv(key, "")


async def set_setting(key: str, value: str) -> None:
    """Set a setting in the database."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""
            INSERT INTO settings (key, value, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value,
                updated_at = CURRENT_TIMESTAMP
        """, (key, value))
        await db.commit()


def update_env_in_memory(settings: dict) -> None:
    """Update environment variables in the running process."""
    for key, value in settings.items():
        if value and value.strip():
            os.environ[key] = value


def write_env_file(settings: dict) -> None:
    """Write settings to .env file."""
    existing = {}
    if ENV_PATH.exists():
        with open(ENV_PATH, "r") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    existing[key.strip()] = value.strip()

    for key, value in settings.items():
        if value is not None and value.strip():
            existing[key] = value

    with open(ENV_PATH, "w") as f:
        for key, value in existing.items():
            f.write(f"{key}={value}\n")


@router.get("")
async def get_settings():
    """Get all settings with masked sensitive values and connection status."""
    settings = {}

    for key in SETTINGS_KEYS:
        db_value = await get_setting(key)
        if db_value:
            settings[key] = {
                "masked": mask_value(db_value),
                "has_value": True
            }
        else:
            env_value = os.getenv(key, "")
            settings[key] = {
                "masked": mask_value(env_value) if env_value else "",
                "has_value": bool(env_value)
            }

    # Check if X is configured (needs at least bearer token)
    x_configured = settings["X_BEARER_TOKEN"]["has_value"]
    openai_configured = settings["OPENAI_API_KEY"]["has_value"]

    return {
        "settings": settings,
        "x_configured": x_configured,
        "openai_configured": openai_configured
    }


@router.patch("")
async def update_settings(updates: SettingsUpdate):
    """Update settings, write to .env, and update in memory."""
    updated = {}
    env_updates = {}

    update_dict = updates.model_dump(exclude_none=True)

    for key, value in update_dict.items():
        if value and value.strip():
            await set_setting(key, value)
            env_updates[key] = value
            updated[key] = True

    if env_updates:
        try:
            write_env_file(env_updates)
            update_env_in_memory(env_updates)
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to save settings: {str(e)}"
            )

    return {
        "status": "success",
        "message": "Settings saved",
        "updated": list(updated.keys())
    }


@router.post("/test/x")
async def test_x_connection(credentials: TestCredentials = None):
    """Test X API connection with provided or stored credentials."""
    # Use provided token or get from storage
    if credentials and credentials.X_BEARER_TOKEN:
        bearer_token = credentials.X_BEARER_TOKEN
    else:
        bearer_token = await get_credential("X_BEARER_TOKEN")

    if not bearer_token:
        return {
            "success": False,
            "error": "No bearer token configured"
        }

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://api.twitter.com/2/users/me",
                headers={"Authorization": f"Bearer {bearer_token}"},
                timeout=10.0
            )

            if response.status_code == 200:
                data = response.json()
                user = data.get("data", {})
                return {
                    "success": True,
                    "username": user.get("username"),
                    "name": user.get("name")
                }
            elif response.status_code == 401:
                return {
                    "success": False,
                    "error": "Invalid or expired token"
                }
            else:
                return {
                    "success": False,
                    "error": f"API error: {response.status_code}"
                }
    except httpx.TimeoutException:
        return {
            "success": False,
            "error": "Connection timed out"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


@router.post("/test/openai")
async def test_openai_connection(credentials: TestCredentials = None):
    """Test OpenAI API connection with provided or stored credentials."""
    if credentials and credentials.OPENAI_API_KEY:
        api_key = credentials.OPENAI_API_KEY
    else:
        api_key = await get_credential("OPENAI_API_KEY")

    if not api_key:
        return {
            "success": False,
            "error": "No API key configured"
        }

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://api.openai.com/v1/models",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=10.0
            )

            if response.status_code == 200:
                return {
                    "success": True,
                    "message": "Connected to OpenAI"
                }
            elif response.status_code == 401:
                return {
                    "success": False,
                    "error": "Invalid API key"
                }
            else:
                return {
                    "success": False,
                    "error": f"API error: {response.status_code}"
                }
    except httpx.TimeoutException:
        return {
            "success": False,
            "error": "Connection timed out"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }
