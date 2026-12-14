"""Pydantic request and response schemas for the UA Music API."""

from typing import List, Optional
from pydantic import BaseModel, Field

from shared.models import PostSource, PostStatus


class HealthResponse(BaseModel):
    status: str = Field(..., examples=["ok"])
    service: str = Field(..., examples=["ua-music-api"])
    version: str = Field(..., examples=["1.0.0"])


class PostCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="Post title")
    content: str = Field(..., min_length=1, description="Main post text")
    hashtags: List[str] = Field(default_factory=list, description="List of hashtags")
    source_type: PostSource = Field(default=PostSource.SONG_TEXT)
    source_ref: str = Field(default="", description="Source URL or reference")
    status: PostStatus = Field(default=PostStatus.DRAFT)


class PostUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    content: Optional[str] = Field(None, min_length=1)
    status: Optional[PostStatus] = None
    review_notes: Optional[str] = None


class PostApproveRequest(BaseModel):
    notes: Optional[str] = Field(None, description="Optional editorial approval notes")


class SongGenerateRequest(BaseModel):
    query: str = Field(
        ...,
        min_length=1,
        description="YouTube URL or song title/artist",
        examples=["Океан Ельзи - Обійми"],
    )
    custom_instructions: Optional[str] = Field(
        None,
        description="Optional extra instructions for Gemini AI",
    )


class MessageResponse(BaseModel):
    message: str
    id: Optional[str] = None
