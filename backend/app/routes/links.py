"""Link authenticity/safety check endpoint."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.schemas.audit import LinkCheck
from app.services.link_service import check_url

router = APIRouter(prefix="/api/links", tags=["links"])


class LinkCheckRequest(BaseModel):
    url: str = Field(..., min_length=4, max_length=2048)
    inspect_content: bool = False
    use_ai: bool = False


@router.post("/check", response_model=LinkCheck)
async def check_link(body: LinkCheckRequest):
    url = body.url.strip()
    if not url.lower().startswith(("http://", "https://", "www.")):
        url = "https://" + url
    try:
        return await check_url(url, inspect_content=body.inspect_content, use_ai=body.use_ai)
    except Exception as e:
        raise HTTPException(422, f"Could not check link: {type(e).__name__}") from e
