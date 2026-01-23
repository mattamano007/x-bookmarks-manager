"""
User authentication routes.
"""

import secrets
from fastapi import APIRouter, HTTPException, Response, Cookie
from pydantic import BaseModel
from typing import Optional

router = APIRouter(prefix="/api/user", tags=["user"])

# Hardcoded credentials
VALID_USERNAME = "gtm@muditastudios.com"
VALID_PASSWORD = "Mudita"

# Session storage (in production, use Redis or database)
active_sessions = set()


class LoginRequest(BaseModel):
    username: str
    password: str


def create_session_token() -> str:
    """Generate a secure session token."""
    return secrets.token_urlsafe(32)


def is_valid_session(token: str) -> bool:
    """Check if session token is valid."""
    return token in active_sessions


@router.post("/login")
async def login(request: LoginRequest, response: Response):
    """Authenticate user and create session."""
    if request.username == VALID_USERNAME and request.password == VALID_PASSWORD:
        token = create_session_token()
        active_sessions.add(token)

        response.set_cookie(
            key="session_token",
            value=token,
            httponly=True,
            max_age=60 * 60 * 24 * 7,  # 7 days
            samesite="lax"
        )

        return {"success": True, "message": "Login successful"}

    raise HTTPException(status_code=401, detail="Invalid credentials")


@router.post("/logout")
async def logout(response: Response, session_token: Optional[str] = Cookie(None)):
    """End user session."""
    if session_token and session_token in active_sessions:
        active_sessions.discard(session_token)

    response.delete_cookie("session_token")
    return {"success": True, "message": "Logged out"}


@router.get("/session")
async def check_session(session_token: Optional[str] = Cookie(None)):
    """Check if user has valid session."""
    if session_token and is_valid_session(session_token):
        return {"authenticated": True, "username": VALID_USERNAME}
    return {"authenticated": False}
