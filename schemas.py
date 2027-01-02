from datetime import UTC, datetime
from math import ceil
from typing import Annotated, Generic, TypeVar

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    HttpUrl,
    StringConstraints,
    computed_field,
    field_validator,
    model_validator,
)

from config import settings
from models import MediaType, ReactionType, UserCollectionRole, UserRole

T = TypeVar("T")


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class LogoutRequest(RefreshTokenRequest):
    all_sessions: bool = False


class TokenData(BaseModel):
    username: str | None = None


class UserBase(BaseModel):
    username: str = Field(min_length=3, max_length=30)


class RegistrationResult(BaseModel):
    user: "UserRetrievePrivate"
    verification_token: str | None = None


class UserCreate(UserBase):
    email: EmailStr | None = None
    password: str = Field(min_length=8, max_length=128)
    password2: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def passwords_match(self) -> "UserCreate":
        if self.password != self.password2:
            raise ValueError("Passwords do not match.")
        return self


class UserUpdateEmail(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=1, max_length=256)
    password: str = Field(min_length=8, max_length=128)
    password2: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def passwords_match(self) -> "PasswordResetConfirm":
        if self.password != self.password2:
            raise ValueError("Passwords do not match.")
        return self


def _profile_image_url(blob: str | None) -> HttpUrl | None:
    if not blob:
        return None
    return HttpUrl(f"{settings.base_url}/api/users/profile-image/{blob}")


class UserRetrievePublic(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    profile_image: str | None = Field(default=None, exclude=True)

    @computed_field
    def profile_image_url(self) -> HttpUrl | None:
        return _profile_image_url(self.profile_image)


class CollectionMember(UserRetrievePublic):
    user_role: UserCollectionRole


class UserRetrievePrivate(UserRetrievePublic):
    email: EmailStr
    is_verified: bool
    user_role: UserRole


class ChatMessageCreate(BaseModel):
    content: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]


class ChatMessageRead(BaseModel):
    id: int
    chat_id: int
    # Both are None for a member who has since left the group.
    sender_id: int | None
    sender_username: str | None
    sender_profile_image: str | None = Field(default=None, exclude=True)
    content: str
    created_at: datetime

    @computed_field
    def sender_profile_image_url(self) -> HttpUrl | None:
        return _profile_image_url(self.sender_profile_image)

    @field_validator("created_at")
    @classmethod
    def assume_utc(cls, value: datetime) -> datetime:
        # SQLite drops the timezone, which browsers would read as local time.
        return value if value.tzinfo else value.replace(tzinfo=UTC)


class ChatHistory(BaseModel):
    messages: list[ChatMessageRead]
    has_more: bool
    can_send: bool


class ChatReadUpdate(BaseModel):
    message_id: int


class ChatUnread(BaseModel):
    user_ids: list[int]
    collection_ids: list[int]


class VerificationRequestResponse(BaseModel):
    detail: str


class VerificationTokenRequest(BaseModel):
    token: str = Field(min_length=1, max_length=256)


class ReactionBase(BaseModel):
    type: ReactionType


class ReactionCreate(ReactionBase):
    pass


class ReactionRetrieve(ReactionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user: UserRetrievePublic


class CommentBase(BaseModel):
    content: str = Field(min_length=1, max_length=1000)


class CommentCreate(CommentBase):
    pass


class CommentRetrieve(CommentBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    author: UserRetrievePublic | None


class MediaBulkAction(BaseModel):
    collection_id: int
    media_ids: list[int] = Field(min_length=1)


class MediaBase(BaseModel):
    file_path: str
    media_type: MediaType


class MediaRetrieve(MediaBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    collection_id: int
    uploaded_at: datetime
    popularity_score: int = 0
    uploaded_by: UserRetrievePublic | None

    @computed_field
    def media_url(self) -> HttpUrl:
        base_url = settings.base_url
        endpoint = "/api/media/media-object"
        collection_id = self.collection_id
        blob = self.file_path
        return HttpUrl(f"{base_url}{endpoint}/{collection_id}/{blob}")

    @computed_field
    def thumbnail_url(self) -> HttpUrl:
        base_url = settings.base_url
        endpoint = "/api/media/media-thumbnail"
        collection_id = self.collection_id
        blob = self.file_path
        return HttpUrl(f"{base_url}{endpoint}/{collection_id}/{blob}")


class MediaRetrieveDetailed(MediaRetrieve):
    comments: list["CommentRetrieve"] = Field(default_factory=list)
    reactions: list["ReactionRetrieve"] = Field(default_factory=list)


class CollectionBase(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=300)


class CollectionCreate(CollectionBase):
    pass


class CollectionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=300)
    cover_image_id: int | None = Field(
        default=None, description="ID of the cover image media"
    )


class CollectionRetrieve(CollectionBase):
    model_config = ConfigDict(from_attributes=True)
    id: int

    created_at: datetime
    number_members: int = 1
    number_items: int = 0
    last_activity: datetime | None = None
    cover_image: MediaRetrieve | None = None


class PaginatedResponse(BaseModel, Generic[T]):  # noqa
    total_items: int
    page: int
    per_page: int
    total_pages: int
    items: list[T]

    @classmethod
    def from_items(
        cls,
        items: list[T],
        *,  # next parameters must be specified as keyword arguments
        page: int,
        per_page: int,
    ) -> "PaginatedResponse[T]":
        total_items = len(items)
        total_pages = ceil(total_items / per_page) if total_items else 0
        start_index = (page - 1) * per_page
        end_index = start_index + per_page

        paginated_items = list(items[start_index:end_index])

        return cls(
            total_items=total_items,
            page=page,
            per_page=per_page,
            total_pages=total_pages,
            items=paginated_items,
        )


class CollectionRetrieveDetailed(CollectionRetrieve):
    current_user_role: UserCollectionRole
    created_by_id: int | None
    created_by: UserRetrievePublic | None
    members_count: int
    members: list[CollectionMember] = Field(default_factory=list)
    total_items: int
    page: int
    per_page: int
    total_pages: int
    media: list[MediaRetrieve] = Field(default_factory=list)


class CollectionInvitationRetrieve(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    collection_id: int
    token_hash: str
    valid_until: datetime
