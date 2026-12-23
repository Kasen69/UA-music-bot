from typing import List, Literal, Optional, Union
from pydantic import BaseModel, Field

from shared.models import PostItem, PostSource, PostStatus, PostType, UserPublic, UserRole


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
    post_type: PostType = Field(default=PostType.MUSIC)
    scheduled_at: Optional[str] = Field(None, description="ISO-8601 UTC scheduled publish datetime")
    auto_publish: bool = Field(default=False)


class PostUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    content: Optional[str] = Field(None, min_length=1)
    hashtags: Optional[List[str]] = None
    status: Optional[PostStatus] = None
    review_notes: Optional[str] = None
    post_type: Optional[PostType] = None
    scheduled_at: Optional[str] = None
    clear_schedule: bool = False
    auto_publish: Optional[bool] = None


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


class PostPublishRequest(BaseModel):
    target: Literal["channel", "manager"] = Field(
        default="channel",
        description="Publish to configured Telegram channel or send preview to manager",
    )
    chat_id: Optional[Union[str, int]] = Field(
        None,
        description="Optional override chat_id or @username",
    )


class PostPublishResponse(BaseModel):
    message: str
    post: PostItem
    telegram_message_id: int
    telegram_message_ids: List[int] = Field(default_factory=list)
    chat_id: str
    target: str
    has_image: bool = False
    image_count: int = 0
    has_audio: bool = False


class TelegramSyncResponse(BaseModel):
    checked: int
    reverted_count: int
    reverted_ids: List[str] = Field(default_factory=list)
    posts: List[PostItem] = Field(default_factory=list)


class AutoPublishRunResponse(BaseModel):
    published_count: int
    published_ids: List[str] = Field(default_factory=list)
    posts: List[PostItem] = Field(default_factory=list)


class LogClearResponse(BaseModel):
    message: str
    cleared: int


class TelegramStatusResponse(BaseModel):
    bot_configured: bool
    channel_username: str
    manager_id: int
    connected: bool
    bot_username: Optional[str] = None
    bot_name: Optional[str] = None
    error: Optional[str] = None


class LoginRequest(BaseModel):
    login: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=4, max_length=128)


class UserCreateRequest(BaseModel):
    login: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=4, max_length=128)
    username: str = Field(..., min_length=1, max_length=64)
    role: UserRole = Field(default=UserRole.EDITOR)


class UserUpdateRequest(BaseModel):
    username: Optional[str] = Field(None, min_length=1, max_length=64)
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None
    new_password: Optional[str] = Field(None, min_length=4, max_length=128)
