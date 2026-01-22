"""
AI Processing module using OpenAI GPT-4 for:
- Tweet categorization
- Tag extraction
- URL/business research
"""

import os
import json
import asyncio
import httpx
from typing import Optional, List, Dict, Any
from openai import AsyncOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential


class AIProcessor:
    """AI processor for categorization and research tasks."""

    CATEGORIES = [
        "marketing_tools",
        "business_insights",
        "technical_resources",
        "industry_news",
        "ai_ml",
        "productivity",
        "design",
        "startup",
        "other"
    ]

    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.client = AsyncOpenAI(api_key=self.api_key)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
    async def categorize_tweet(self, tweet_text: str, urls: List[Dict] = None) -> Dict[str, Any]:
        """
        Categorize a tweet and extract tags using GPT-4.
        Returns category, tags, and a brief summary.
        """
        url_context = ""
        if urls:
            url_titles = [u.get("title", u.get("display_url", "")) for u in urls if u]
            if url_titles:
                url_context = f"\nLinked content hints: {', '.join(url_titles)}"

        prompt = f"""Analyze this tweet and categorize it.

Tweet: "{tweet_text}"{url_context}

Available categories:
- marketing_tools: Marketing software, tools, growth hacks, advertising strategies
- business_insights: Business strategy, entrepreneurship tips, case studies, revenue insights
- technical_resources: Programming tutorials, dev tools, technical guides, documentation
- industry_news: News, announcements, trends, industry updates
- ai_ml: AI tools, machine learning, LLMs, AI products and research
- productivity: Productivity tips, tools, time management, workflows
- design: UI/UX design, graphic design, design tools, visual content
- startup: Startup advice, fundraising, founder stories, company building
- other: Doesn't fit other categories

Respond in JSON format only:
{{
    "category": "category_name",
    "tags": ["tag1", "tag2", "tag3"],
    "summary": "One sentence summary of the tweet's value",
    "confidence": 0.95
}}"""

        try:
            response = await self.client.chat.completions.create(
                model="gpt-4-turbo-preview",
                messages=[
                    {"role": "system", "content": "You are a content categorization assistant. Respond only with valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=300,
                response_format={"type": "json_object"}
            )

            result = json.loads(response.choices[0].message.content)

            # Validate category
            if result.get("category") not in self.CATEGORIES:
                result["category"] = "other"

            return result

        except Exception as e:
            print(f"Error categorizing tweet: {e}")
            return {
                "category": "other",
                "tags": [],
                "summary": "",
                "confidence": 0.0,
                "error": str(e)
            }

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(min=2, max=20))
    async def research_url(self, url: str, tweet_context: str = "") -> Dict[str, Any]:
        """
        Research a URL/business using GPT-4.
        Gathers company info, pricing, features, competitors.
        """
        prompt = f"""Research this URL/product and provide comprehensive information.

URL: {url}
Tweet context: "{tweet_context}"

Provide detailed research in this JSON format:
{{
    "company_name": "Name of the company/product",
    "description": "What it does in 2-3 sentences",
    "pricing": "Pricing information if available (free, freemium, paid plans, etc.)",
    "key_features": ["feature1", "feature2", "feature3"],
    "use_cases": ["use_case1", "use_case2"],
    "target_audience": "Who this is for",
    "competitors": ["competitor1", "competitor2"],
    "pros": ["pro1", "pro2"],
    "cons": ["con1", "con2"],
    "verdict": "One sentence assessment of when to use this"
}}

If you cannot determine information, use null for that field. Be concise but informative."""

        try:
            response = await self.client.chat.completions.create(
                model="gpt-4-turbo-preview",
                messages=[
                    {"role": "system", "content": "You are a product research analyst. Provide accurate, helpful research about tools and services. Respond only with valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.5,
                max_tokens=800,
                response_format={"type": "json_object"}
            )

            result = json.loads(response.choices[0].message.content)
            result["url"] = url
            result["researched"] = True
            return result

        except Exception as e:
            print(f"Error researching URL {url}: {e}")
            return {
                "url": url,
                "company_name": None,
                "description": None,
                "error": str(e),
                "researched": False
            }

    async def batch_categorize(
        self,
        bookmarks: List[Dict[str, Any]],
        on_progress: callable = None
    ) -> List[Dict[str, Any]]:
        """
        Categorize multiple bookmarks with rate limiting.
        """
        results = []

        for i, bookmark in enumerate(bookmarks):
            urls = json.loads(bookmark.get("urls", "[]")) if isinstance(bookmark.get("urls"), str) else bookmark.get("urls", [])

            result = await self.categorize_tweet(
                tweet_text=bookmark.get("text", ""),
                urls=urls
            )

            result["bookmark_id"] = bookmark.get("id")
            results.append(result)

            if on_progress:
                await on_progress(i + 1, len(bookmarks), result)

            # Rate limiting: ~20 requests per minute for GPT-4
            await asyncio.sleep(0.5)

        return results

    async def batch_research(
        self,
        bookmarks: List[Dict[str, Any]],
        on_progress: callable = None
    ) -> List[Dict[str, Any]]:
        """
        Research URLs from multiple bookmarks.
        """
        results = []

        for i, bookmark in enumerate(bookmarks):
            urls = json.loads(bookmark.get("urls", "[]")) if isinstance(bookmark.get("urls"), str) else bookmark.get("urls", [])

            bookmark_research = []
            for url_data in urls:
                url = url_data.get("url") if isinstance(url_data, dict) else url_data

                research = await self.research_url(
                    url=url,
                    tweet_context=bookmark.get("text", "")
                )

                research["bookmark_id"] = bookmark.get("id")
                bookmark_research.append(research)

                # Rate limiting
                await asyncio.sleep(1)

            results.append({
                "bookmark_id": bookmark.get("id"),
                "research": bookmark_research
            })

            if on_progress:
                await on_progress(i + 1, len(bookmarks))

        return results

    async def smart_search(self, query: str, bookmarks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Use AI to understand a natural language query and return relevant bookmarks.
        E.g., "I need a marketing tool for email automation"
        """
        # First, understand the query
        prompt = f"""A user is searching their bookmarks with this query:
"{query}"

Extract the search intent:
{{
    "intent": "what they're looking for",
    "category_hints": ["likely categories"],
    "keywords": ["important keywords to match"],
    "requirements": ["specific requirements mentioned"]
}}"""

        try:
            response = await self.client.chat.completions.create(
                model="gpt-4-turbo-preview",
                messages=[
                    {"role": "system", "content": "Extract search intent from user queries. Respond with JSON only."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=200,
                response_format={"type": "json_object"}
            )

            intent = json.loads(response.choices[0].message.content)

            # Now score bookmarks against the intent
            scored_bookmarks = []
            for bookmark in bookmarks:
                score = 0
                text = bookmark.get("text", "").lower()
                category = bookmark.get("category", "")
                summary = bookmark.get("ai_summary", "").lower()

                # Check category match
                for cat in intent.get("category_hints", []):
                    if cat.lower() in category.lower():
                        score += 3

                # Check keyword matches
                for keyword in intent.get("keywords", []):
                    if keyword.lower() in text or keyword.lower() in summary:
                        score += 2

                if score > 0:
                    scored_bookmarks.append((score, bookmark))

            # Sort by score and return top results
            scored_bookmarks.sort(key=lambda x: x[0], reverse=True)
            return [b for _, b in scored_bookmarks[:20]]

        except Exception as e:
            print(f"Smart search error: {e}")
            return []


# Singleton instance
_processor: Optional[AIProcessor] = None


def get_ai_processor() -> AIProcessor:
    """Get or create the AI processor singleton."""
    global _processor
    if _processor is None:
        _processor = AIProcessor()
    return _processor
