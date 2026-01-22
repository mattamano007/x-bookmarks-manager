"""
X (Twitter) API v2 Integration for fetching bookmarks.
Handles OAuth 2.0 authentication and pagination.
"""

import os
import httpx
import json
import base64
import hashlib
import secrets
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple
from urllib.parse import urlencode
from tenacity import retry, stop_after_attempt, wait_exponential

# X API v2 endpoints
X_API_BASE = "https://api.twitter.com/2"
X_AUTH_URL = "https://twitter.com/i/oauth2/authorize"
X_TOKEN_URL = "https://api.twitter.com/2/oauth2/token"


class XAPIClient:
    """Client for interacting with X API v2."""

    def __init__(
        self,
        client_id: str = None,
        client_secret: str = None,
        access_token: str = None,
        refresh_token: str = None,
        bearer_token: str = None
    ):
        self.client_id = client_id or os.getenv("X_CLIENT_ID")
        self.client_secret = client_secret or os.getenv("X_CLIENT_SECRET")
        self.access_token = access_token or os.getenv("X_ACCESS_TOKEN")
        self.refresh_token = refresh_token or os.getenv("X_REFRESH_TOKEN")
        self.bearer_token = bearer_token or os.getenv("X_BEARER_TOKEN")
        self._user_id = None

    def generate_pkce(self) -> Tuple[str, str]:
        """Generate PKCE code verifier and challenge."""
        code_verifier = secrets.token_urlsafe(32)
        code_challenge = base64.urlsafe_b64encode(
            hashlib.sha256(code_verifier.encode()).digest()
        ).decode().rstrip("=")
        return code_verifier, code_challenge

    def get_authorization_url(self, redirect_uri: str, state: str = None) -> Tuple[str, str]:
        """
        Generate OAuth 2.0 authorization URL.
        Returns (auth_url, code_verifier) - store code_verifier for token exchange.
        """
        code_verifier, code_challenge = self.generate_pkce()
        state = state or secrets.token_urlsafe(16)

        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": redirect_uri,
            "scope": "bookmark.read bookmark.write tweet.read users.read offline.access",
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256"
        }

        auth_url = f"{X_AUTH_URL}?{urlencode(params)}"
        return auth_url, code_verifier

    async def exchange_code_for_tokens(
        self,
        code: str,
        redirect_uri: str,
        code_verifier: str
    ) -> Dict[str, str]:
        """Exchange authorization code for access and refresh tokens."""
        async with httpx.AsyncClient() as client:
            # Create Basic auth header
            credentials = f"{self.client_id}:{self.client_secret}"
            basic_auth = base64.b64encode(credentials.encode()).decode()

            response = await client.post(
                X_TOKEN_URL,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Authorization": f"Basic {basic_auth}"
                },
                data={
                    "code": code,
                    "grant_type": "authorization_code",
                    "redirect_uri": redirect_uri,
                    "code_verifier": code_verifier
                }
            )

            if response.status_code != 200:
                raise Exception(f"Token exchange failed: {response.text}")

            tokens = response.json()
            self.access_token = tokens.get("access_token")
            self.refresh_token = tokens.get("refresh_token")
            return tokens

    async def refresh_access_token(self) -> Dict[str, str]:
        """Refresh the access token using the refresh token."""
        if not self.refresh_token:
            raise Exception("No refresh token available")

        async with httpx.AsyncClient() as client:
            credentials = f"{self.client_id}:{self.client_secret}"
            basic_auth = base64.b64encode(credentials.encode()).decode()

            response = await client.post(
                X_TOKEN_URL,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Authorization": f"Basic {basic_auth}"
                },
                data={
                    "refresh_token": self.refresh_token,
                    "grant_type": "refresh_token"
                }
            )

            if response.status_code != 200:
                raise Exception(f"Token refresh failed: {response.text}")

            tokens = response.json()
            self.access_token = tokens.get("access_token")
            self.refresh_token = tokens.get("refresh_token", self.refresh_token)
            return tokens

    def _get_headers(self, use_user_context: bool = True) -> Dict[str, str]:
        """Get headers for API requests."""
        if use_user_context and self.access_token:
            return {"Authorization": f"Bearer {self.access_token}"}
        elif self.bearer_token:
            return {"Authorization": f"Bearer {self.bearer_token}"}
        else:
            raise Exception("No valid authentication token available")

    async def get_me(self) -> Dict[str, Any]:
        """Get the authenticated user's info."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{X_API_BASE}/users/me",
                headers=self._get_headers(),
                params={"user.fields": "id,name,username,profile_image_url"}
            )

            if response.status_code == 401:
                # Try refreshing token
                await self.refresh_access_token()
                response = await client.get(
                    f"{X_API_BASE}/users/me",
                    headers=self._get_headers(),
                    params={"user.fields": "id,name,username,profile_image_url"}
                )

            if response.status_code != 200:
                raise Exception(f"Failed to get user info: {response.text}")

            data = response.json()
            self._user_id = data.get("data", {}).get("id")
            return data.get("data", {})

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
    async def get_bookmarks(
        self,
        user_id: str = None,
        pagination_token: str = None,
        max_results: int = 100
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """
        Fetch bookmarks for a user with pagination.
        Returns (bookmarks, next_pagination_token).
        """
        if not user_id:
            if not self._user_id:
                await self.get_me()
            user_id = self._user_id

        params = {
            "max_results": min(max_results, 100),
            "tweet.fields": "id,text,author_id,created_at,entities,public_metrics,attachments",
            "expansions": "author_id,attachments.media_keys",
            "user.fields": "id,name,username,profile_image_url",
            "media.fields": "url,preview_image_url,type"
        }

        if pagination_token:
            params["pagination_token"] = pagination_token

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{X_API_BASE}/users/{user_id}/bookmarks",
                headers=self._get_headers(),
                params=params
            )

            if response.status_code == 401:
                # Try refreshing token
                await self.refresh_access_token()
                response = await client.get(
                    f"{X_API_BASE}/users/{user_id}/bookmarks",
                    headers=self._get_headers(),
                    params=params
                )

            if response.status_code == 429:
                # Rate limited
                retry_after = int(response.headers.get("retry-after", 60))
                raise Exception(f"Rate limited. Retry after {retry_after} seconds")

            if response.status_code != 200:
                raise Exception(f"Failed to get bookmarks: {response.text}")

            data = response.json()
            tweets = data.get("data", [])
            includes = data.get("includes", {})
            meta = data.get("meta", {})

            # Build user lookup
            users = {u["id"]: u for u in includes.get("users", [])}
            # Build media lookup
            media = {m["media_key"]: m for m in includes.get("media", [])}

            # Process tweets
            processed_bookmarks = []
            for tweet in tweets:
                author = users.get(tweet.get("author_id"), {})

                # Extract URLs from entities
                urls = []
                entities = tweet.get("entities", {})
                for url_entity in entities.get("urls", []):
                    expanded_url = url_entity.get("expanded_url", url_entity.get("url"))
                    # Skip Twitter/X internal URLs
                    if expanded_url and not any(
                        domain in expanded_url
                        for domain in ["twitter.com", "x.com", "t.co"]
                    ):
                        urls.append({
                            "url": expanded_url,
                            "display_url": url_entity.get("display_url"),
                            "title": url_entity.get("title"),
                            "description": url_entity.get("description")
                        })

                # Extract media URLs
                media_urls = []
                attachments = tweet.get("attachments", {})
                for media_key in attachments.get("media_keys", []):
                    media_item = media.get(media_key, {})
                    if media_item:
                        media_urls.append({
                            "type": media_item.get("type"),
                            "url": media_item.get("url") or media_item.get("preview_image_url")
                        })

                processed_bookmarks.append({
                    "id": f"bm_{tweet['id']}",
                    "tweet_id": tweet["id"],
                    "text": tweet.get("text", ""),
                    "author_id": tweet.get("author_id"),
                    "author_username": author.get("username"),
                    "author_name": author.get("name"),
                    "tweet_url": f"https://x.com/{author.get('username')}/status/{tweet['id']}",
                    "created_at": tweet.get("created_at"),
                    "media_urls": media_urls,
                    "urls": urls,
                    "metrics": tweet.get("public_metrics", {}),
                    "raw_data": tweet
                })

            next_token = meta.get("next_token")
            return processed_bookmarks, next_token

    async def fetch_all_bookmarks(
        self,
        max_pages: int = 50,
        on_page_fetched: callable = None
    ) -> List[Dict[str, Any]]:
        """
        Fetch all bookmarks with pagination.
        Optional callback for each page fetched.
        """
        all_bookmarks = []
        pagination_token = None
        page = 0

        while page < max_pages:
            bookmarks, next_token = await self.get_bookmarks(
                pagination_token=pagination_token
            )

            if not bookmarks:
                break

            all_bookmarks.extend(bookmarks)

            if on_page_fetched:
                await on_page_fetched(bookmarks, page + 1)

            if not next_token:
                break

            pagination_token = next_token
            page += 1

        return all_bookmarks


# Singleton instance
_client: Optional[XAPIClient] = None


def get_x_client() -> XAPIClient:
    """Get or create the X API client singleton."""
    global _client
    if _client is None:
        _client = XAPIClient()
    return _client
