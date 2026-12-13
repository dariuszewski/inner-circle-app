from models import VerificationTokenPurpose


class CollectionNotFoundError(Exception):
    def __init__(self, collection_id: int) -> None:
        super().__init__("Collection not found.")
        self.collection_id = collection_id


class CollectionAccessDeniedError(Exception):
    def __init__(self, collection_id: int, user_id: int) -> None:
        super().__init__("Access denied.")
        self.collection_id = collection_id
        self.user_id = user_id


class InvalidCollectionCoverError(Exception):
    def __init__(self, cover_image_id: int, collection_id: int) -> None:
        super().__init__("Cover image must belong to this collection.")
        self.cover_image_id = cover_image_id
        self.collection_id = collection_id


class CollectionMembershipChangedError(Exception):
    def __init__(self, collection_id: int) -> None:
        super().__init__("Collection membership changed; please try again.")
        self.collection_id = collection_id


class InvalidCollectionInvitationError(Exception):
    def __init__(self) -> None:
        super().__init__("Invalid or expired invitation token.")


class MediaAccessDeniedError(Exception):
    def __init__(self, media_id: int, user_id: int) -> None:
        super().__init__("Media not found or access denied.")
        self.media_id = media_id
        self.user_id = user_id


class CommentAccessDeniedError(Exception):
    def __init__(self, comment_id: int, user_id: int) -> None:
        super().__init__("Comment not found or access denied.")
        self.comment_id = comment_id
        self.user_id = user_id


class ReactionAccessDeniedError(Exception):
    def __init__(self, media_id: int, user_id: int) -> None:
        super().__init__("Reaction not found or access denied.")
        self.media_id = media_id
        self.user_id = user_id


class StorageOperationError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)


class FileTooLargeError(Exception):
    def __init__(self, file_size: int, max_file_size: int) -> None:
        super().__init__(
            f"File size {file_size} bytes exceeds the "
            f"maximum allowed size of {max_file_size} bytes."
        )
        self.file_size = file_size
        self.max_file_size = max_file_size


class StorageLimitExceededError(Exception):
    def __init__(
        self, current_storage: int, requested_storage: int, max_storage: int
    ) -> None:
        super().__init__(
            f"Storage limit exceeded. Current storage: {current_storage} bytes, "
            f"Requested storage: {requested_storage} bytes, "
            f"Maximum allowed storage: {max_storage} bytes."
        )
        self.current_storage = current_storage
        self.requested_storage = requested_storage
        self.max_storage = max_storage


class LoginFailedError(Exception):
    def __init__(self) -> None:
        super().__init__("Incorrect username or password.")


class InvalidRefreshTokenError(Exception):
    def __init__(self) -> None:
        super().__init__("Invalid refresh token.")


class RefreshTokenReuseDetectedError(Exception):
    def __init__(self) -> None:
        super().__init__("Refresh token reuse detected; family invalidated.")


class RefreshTokenExpiredError(Exception):
    def __init__(self) -> None:
        super().__init__("Refresh token has expired.")


class RefreshTokenRevokedError(Exception):
    def __init__(self) -> None:
        super().__init__("Refresh token has been revoked.")


class UserNoLongerExistsError(Exception):
    def __init__(self) -> None:
        super().__init__("User no longer exists.")


class UserAlreadyExistsError(Exception):
    def __init__(self) -> None:
        super().__init__("Username or email already exists.")


class DemoAccountRequiredError(Exception):
    def __init__(self) -> None:
        super().__init__("Only demo accounts can register a real email.")


class EmailAlreadyInUseError(Exception):
    def __init__(self) -> None:
        super().__init__("Email already in use.")


class EmailUnchangedError(Exception):
    def __init__(self) -> None:
        super().__init__("New email cannot be the same as the current email.")


class UsernameAlreadyInUseError(Exception):
    def __init__(self) -> None:
        super().__init__("Username already in use.")


class InvalidProfileImageTypeError(Exception):
    def __init__(self) -> None:
        super().__init__("Invalid file type. Only image files are allowed.")


class ExpiredOrInvalidTokenError(Exception):
    def __init__(self) -> None:
        super().__init__("Invalid or expired verification link.")


class InvalidPasswordResetTokenError(Exception):
    def __init__(self) -> None:
        super().__init__("Invalid or expired reset link.")


class InvalidVerificationPurposeError(Exception):
    def __init__(
        self,
        incoming_purpose: VerificationTokenPurpose,
        expected_purpose: VerificationTokenPurpose,
    ) -> None:
        super().__init__(
            f"Invalid verification purpose. Incoming: {incoming_purpose}, "
            f"Expected: {expected_purpose}"
        )
        self.incoming_purpose = incoming_purpose
        self.expected_purpose = expected_purpose


class UnsupportedMediaTypeError(Exception):
    def __init__(self, media_type: str | None) -> None:
        super().__init__(f"Unsupported media type: {media_type or 'unknown'}")
        self.media_type = media_type
