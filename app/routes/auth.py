"""
OAuth authentication routes for X API.
"""

import os
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from ..x_api import get_x_client

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Store for OAuth state (in production, use Redis or database)
oauth_states = {}


@router.get("/login")
async def login(request: Request):
    """Start OAuth 2.0 flow - redirects to X authorization page."""
    client = get_x_client()

    # Determine redirect URI based on request
    host = request.headers.get("host", "localhost:8000")
    scheme = "https" if "https" in str(request.url) else "http"
    redirect_uri = f"{scheme}://{host}/api/auth/callback"

    auth_url, code_verifier = client.get_authorization_url(redirect_uri)

    # Store code_verifier for callback (keyed by state which is in auth_url)
    # In production, store in session or database
    import secrets
    state = secrets.token_urlsafe(16)
    oauth_states[state] = {
        "code_verifier": code_verifier,
        "redirect_uri": redirect_uri
    }

    # Update auth_url with our state
    auth_url = auth_url.replace("state=", f"state={state}&old_state=")

    return {"auth_url": auth_url, "message": "Visit auth_url to authorize the app"}


@router.get("/callback")
async def callback(code: str = None, state: str = None, error: str = None):
    """OAuth callback handler."""
    if error:
        raise HTTPException(status_code=400, detail=f"OAuth error: {error}")

    if not code:
        raise HTTPException(status_code=400, detail="No authorization code received")

    # Get stored OAuth state
    oauth_data = oauth_states.get(state)
    if not oauth_data:
        raise HTTPException(status_code=400, detail="Invalid OAuth state")

    client = get_x_client()

    try:
        tokens = await client.exchange_code_for_tokens(
            code=code,
            redirect_uri=oauth_data["redirect_uri"],
            code_verifier=oauth_data["code_verifier"]
        )

        # Clean up state
        del oauth_states[state]

        # In a real app, save these tokens securely
        return {
            "status": "success",
            "message": "Authentication successful! Save these tokens to your .env file.",
            "tokens": {
                "X_ACCESS_TOKEN": tokens.get("access_token"),
                "X_REFRESH_TOKEN": tokens.get("refresh_token"),
                "expires_in": tokens.get("expires_in")
            }
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Token exchange failed: {str(e)}")


@router.get("/status")
async def auth_status():
    """Check authentication status."""
    client = get_x_client()

    has_tokens = bool(client.access_token)
    user_info = None

    if has_tokens:
        try:
            user_info = await client.get_me()
        except Exception as e:
            return {
                "authenticated": False,
                "error": str(e),
                "message": "Tokens may be expired. Try /api/auth/refresh or re-authenticate."
            }

    return {
        "authenticated": has_tokens and user_info is not None,
        "user": user_info
    }


@router.post("/refresh")
async def refresh_tokens():
    """Refresh access token using refresh token."""
    client = get_x_client()

    if not client.refresh_token:
        raise HTTPException(status_code=400, detail="No refresh token available")

    try:
        tokens = await client.refresh_access_token()
        return {
            "status": "success",
            "message": "Tokens refreshed. Update your .env file.",
            "tokens": {
                "X_ACCESS_TOKEN": tokens.get("access_token"),
                "X_REFRESH_TOKEN": tokens.get("refresh_token")
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Token refresh failed: {str(e)}")
