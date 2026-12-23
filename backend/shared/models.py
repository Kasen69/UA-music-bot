from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class PostStatus(str, Enum):
    DRAFT = "draft"
    REVIEWED = "reviewed"
    APPROVED = "approved"
    PUBLISHED = "published"


class PostSource(str, Enum):
    YOUTUBE = "youtube"
    SONG_TEXT = "song_text"
    IMAGE = "image"


class PostType(str, Enum):
    MUSIC = "music"
    INTERACTIVE = "interactive"


class LogLevel(str, Enum):
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"


class LogCategory(str, Enum):
    POST = "post"
    AI = "ai"
    TELEGRAM = "telegram"
    AUDIO = "audio"
    AUTH = "auth"
    SYSTEM = "system"


class UserRole(str, Enum):
    ADMIN = "admin"
    EDITOR = "editor"


class UserPublic(BaseModel):
    """Public representation of a team member (never exposes hashed_password)."""

    id: int
    login: str
    username: str
    role: UserRole = UserRole.EDITOR
    is_active: bool = True
    created_at: str
    updated_at: str


class LogEntry(BaseModel):
    """Represents an operational log entry displayed in the dashboard Logs tab."""

    id: str = Field(..., description="Unique log identifier")
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    user: str = Field(default="Web UI", description="User or system actor who performed the action")
    level: LogLevel = Field(default=LogLevel.INFO)
    category: LogCategory = Field(default=LogCategory.SYSTEM)
    action: str = Field(..., description="Short action key, e.g. post.published")
    message: str = Field(..., description="Human-readable log summary")
    post_id: Optional[str] = Field(None, description="Related post ID, if applicable")
    details: Dict[str, Any] = Field(default_factory=dict, description="Structured metadata")


class PostItem(BaseModel):
    """Represents a generated song/image post item."""

    id: str = Field(..., description="Unique post identifier")
    title: str = Field(..., description="Post title or headline")
    content: str = Field(..., description="Main post text / review")
    hashtags: List[str] = Field(default_factory=list, description="Recommended hashtags")
    source_type: PostSource = Field(..., description="Source type: youtube, song_text, image")
    source_ref: str = Field("", description="URL, song name, or image file path")
    status: PostStatus = Field(default=PostStatus.DRAFT, description="Review status")
    post_type: PostType = Field(default=PostType.MUSIC, description="music (Mon/Wed/Fri) or interactive (Sat)")
    scheduled_at: Optional[str] = Field(None, description="ISO-8601 UTC scheduled publish datetime")
    auto_publish: bool = Field(default=False, description="Whether background scheduler should auto-publish at scheduled_at")
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    review_notes: Optional[str] = Field(None, description="User notes or review comments")
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Extra metadata like artist, duration, etc.",
    )

    def update_content(
        self,
        new_content: Optional[str] = None,
        new_title: Optional[str] = None,
        new_hashtags: Optional[List[str]] = None,
        new_status: Optional[PostStatus] = None,
        notes: Optional[str] = None,
        post_type: Optional[PostType] = None,
        scheduled_at: Optional[str] = None,
        clear_schedule: bool = False,
        auto_publish: Optional[bool] = None,
    ) -> None:
        """Update post content and refresh updated_at timestamp."""
        if new_content is not None:
            self.content = new_content
        if new_title is not None:
            self.title = new_title
        if new_hashtags is not None:
            self.hashtags = new_hashtags
        if new_status is not None:
            self.status = new_status
        if notes is not None:
            self.review_notes = notes
        if post_type is not None:
            self.post_type = post_type
        if clear_schedule:
            self.scheduled_at = None
            self.auto_publish = False
        elif scheduled_at is not None:
            self.scheduled_at = scheduled_at
        if auto_publish is not None and not clear_schedule:
            self.auto_publish = auto_publish
        self.updated_at = datetime.now(timezone.utc).isoformat()
