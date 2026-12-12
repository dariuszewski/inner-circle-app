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
