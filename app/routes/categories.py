"""
Category API routes.
"""

from fastapi import APIRouter
from ..database import get_all_categories

router = APIRouter(prefix="/api/categories", tags=["categories"])


@router.get("")
async def list_categories():
    """Get all categories with bookmark counts."""
    categories = await get_all_categories()
    return {"categories": categories}
