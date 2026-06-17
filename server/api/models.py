"""
Model catalogue endpoints — the providers/models shown in the UI selector.

  GET /api/models   → { "providers": [...] }   (persisted catalogue or defaults)
  PUT /api/models   → replace the full catalogue, persist to disk, echo it back
"""

from fastapi import APIRouter

from ..core.model_catalog import load_catalog, save_catalog
from ..core.models import SaveCatalogRequest

router = APIRouter()


@router.get("/models")
async def get_models():
    return {"providers": load_catalog()}


@router.put("/models")
async def put_models(req: SaveCatalogRequest):
    providers = [p.model_dump() for p in req.providers]
    save_catalog(providers)
    return {"providers": providers}
