import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from models import UserCollection, UserCollectionRole
from tests.conftest import auth_header, create_test_user, login_user


@pytest.fixture(autouse=True)
def stub_thumbnail_task(monkeypatch: pytest.MonkeyPatch) -> None:
    from routes import media as media_routes

    async def ignore_thumbnails(*_args: object, **_kwargs: object) -> None:
        return None

    async def ignore_bulk_delete(*_args: object, **_kwargs: object) -> None:
        return None

    monkeypatch.setattr(
        media_routes, "bulk_create_and_upload_thumbnails", ignore_thumbnails
    )
    monkeypatch.setattr(
        media_routes, "bulk_delete_blobs_from_storage", ignore_bulk_delete
    )


@pytest.mark.anyio
async def test_upload_and_retrieve_media(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    # Create a test user and log in
    user = await create_test_user(
        client,
        username="passive_user",
        email="passive_user@example.com",
        password="StrongPass123!",
    )

    # Login as the active user
    token = await login_user(client, user["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])

    # Create a collection for the user
    collection_response = await client.post(
        "/api/collections",
        json={"name": "Test Collection", "description": "A test collection."},
        headers=headers,
    )

    # Assert that user can't upload to a bad collection
    media_response = await client.post(
        "/api/media",
        params={"collection_id": 9999},
        files=[
            ("files", ("photo1.jpg", b"fake-image-data", "image/jpeg")),
            ("files", ("photo2.png", b"more-fake-data", "image/png")),
        ],
        headers=headers,
    )
    assert media_response.status_code == 400

    # Assert that user can upload media to the collection
    media_response = await client.post(
        "/api/media",
        params={"collection_id": collection_response.json()["id"]},
        files=[
            ("files", ("photo1.jpg", b"fake-image-data", "image/jpeg")),
            ("files", ("photo2.png", b"more-fake-data", "image/png")),
        ],
        headers=headers,
    )
    assert media_response.status_code == 201

    # Assert that user can retrieve the uploaded media
    media_id = media_response.json()[0]["id"]
    retrieve_response = await client.get(f"/api/media/{media_id}", headers=headers)
    assert retrieve_response.status_code == 200

    # Assert 400 if media not found or user doesn't have access
    bad_retrieve_response = await client.get("/api/media/9999", headers=headers)
    assert bad_retrieve_response.status_code == 400
    assert bad_retrieve_response.json()["detail"] == (
        "Media not found or access denied."
    )

    # Assert user can delete media
    delete_response = await client.delete(f"/api/media/{media_id}", headers=headers)
    assert delete_response.status_code == 204

    # Assert 400 if user tries to delete media they don't have access to
    bad_delete_response = await client.delete("/api/media/9999", headers=headers)
    assert bad_delete_response.status_code == 400


@pytest.mark.anyio
async def test_bulk_delete_selected_media(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_test_user(
        client,
        username="bulk_delete_user",
        email="bulk_delete_user@example.com",
        password="StrongPass123!",
    )
    token = await login_user(client, user["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])

    collection_response = await client.post(
        "/api/collections",
        json={"name": "Bulk delete collection", "description": None},
        headers=headers,
    )
    collection_id = collection_response.json()["id"]

    media_response = await client.post(
        "/api/media",
        params={"collection_id": collection_id},
        files=[
            ("files", ("one.jpg", b"fake-image-one", "image/jpeg")),
            ("files", ("two.jpg", b"fake-image-two", "image/jpeg")),
        ],
        headers=headers,
    )
    media_ids = [item["id"] for item in media_response.json()]

    delete_response = await client.request(
        "DELETE",
        "/api/media/bulk",
        json={
            "collection_id": collection_id,
            "media_ids": [*media_ids, 9999],
        },
        headers=headers,
    )

    assert delete_response.status_code == 200
    assert delete_response.json() == {
        "detail": f"Deleted {len(media_ids)} out of {len(media_ids) + 1} media items.",
    }


@pytest.mark.anyio
async def test_upload_rejects_file_over_maximum_size(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "max_upload_size_bytes", 5)

    user = await create_test_user(
        client,
        username="oversized_user",
        email="oversized_user@example.com",
        password="StrongPass123!",
    )
    token = await login_user(client, user["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])

    collection_response = await client.post(
        "/api/collections",
        json={"name": "Size Test Collection"},
        headers=headers,
    )

    media_response = await client.post(
        "/api/media",
        params={"collection_id": collection_response.json()["id"]},
        files=[("files", ("large.jpg", b"123456", "image/jpeg"))],
        headers=headers,
    )

    assert media_response.status_code == 413


@pytest.mark.anyio
async def test_upload_rejects_user_storage_limit(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "max_upload_size_bytes", 10)
    monkeypatch.setattr(settings, "max_data_storage_per_user_bytes", 5)

    user = await create_test_user(
        client,
        username="storage_limit_user",
        email="storage_limit_user@example.com",
        password="StrongPass123!",
    )
    token = await login_user(client, user["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])

    collection_response = await client.post(
        "/api/collections",
        json={"name": "Storage Test Collection"},
        headers=headers,
    )
    collection_id = collection_response.json()["id"]

    first_upload = await client.post(
        "/api/media",
        params={"collection_id": collection_id},
        files=[("files", ("first.jpg", b"1234", "image/jpeg"))],
        headers=headers,
    )
    assert first_upload.status_code == 201

    second_upload = await client.post(
        "/api/media",
        params={"collection_id": collection_id},
        files=[("files", ("second.jpg", b"12", "image/jpeg"))],
        headers=headers,
    )

    assert second_upload.status_code == 413


@pytest.mark.anyio
async def test_comment_and_reactions(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    # Create a test user and log in
    user = await create_test_user(
        client,
        username="passive_user",
        email="passive_user@example.com",
        password="StrongPass123!",
    )

    # Login as the active user
    token = await login_user(client, user["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])

    # Create a collection for the user
    collection_response = await client.post(
        "/api/collections",
        json={"name": "Test Collection", "description": "A test collection."},
        headers=headers,
    )
    media_response = await client.post(
        "/api/media",
        params={"collection_id": collection_response.json()["id"]},
        files=[
            ("files", ("photo1.jpg", b"fake-image-data", "image/jpeg")),
            ("files", ("photo2.png", b"more-fake-data", "image/png")),
        ],
        headers=headers,
    )

    # Assert that user can comment on the media
    media_id = media_response.json()[0]["id"]
    comment_response = await client.post(
        f"/api/media/comment/{media_id}",
        json={"content": "This is a test comment."},
        headers=headers,
    )
    assert comment_response.status_code == 201

    # Assert that user can react to the media
    reaction_response = await client.post(
        f"/api/media/react/{media_id}",
        json={"type": "like"},
        headers=headers,
    )
    assert reaction_response.status_code == 201

    # Assert that comment and reaction is visible when retrieving media
    retrieve_response = await client.get(f"/api/media/{media_id}", headers=headers)
    assert retrieve_response.status_code == 200
    comment = retrieve_response.json()["comments"][0]
    assert comment["content"] == "This is a test comment."
    assert comment["created_at"]
    assert comment["author"]["username"] == user["username"]
    assert "profile_image_url" in comment["author"]
    reaction = retrieve_response.json()["reactions"][0]
    assert reaction["type"] == "like"

    # Assert that user can delete their comment and reaction
    delete_comment_response = await client.delete(
        f"/api/media/comment/{comment['id']}", headers=headers
    )
    assert delete_comment_response.status_code == 204
    delete_reaction_response = await client.delete(
        f"/api/media/react/{media_id}", headers=headers
    )
    assert delete_reaction_response.status_code == 204

    # Assert that comment and reaction is no longer visible when retrieving media
    retrieve_response_after_delete = await client.get(
        f"/api/media/{media_id}", headers=headers
    )
    assert retrieve_response_after_delete.status_code == 200
    assert len(retrieve_response_after_delete.json()["comments"]) == 0
    assert len(retrieve_response_after_delete.json()["reactions"]) == 0

    # Assert 400 if reaction or comment not found
    bad_delete_comment_response = await client.delete(
        "/api/media/comment/9999", headers=headers
    )
    assert bad_delete_comment_response.status_code == 400
    assert bad_delete_comment_response.json()["detail"] == (
        "Comment not found or access denied."
    )
    bad_delete_reaction_response = await client.delete(
        "/api/media/react/9999", headers=headers
    )
    assert bad_delete_reaction_response.status_code == 400
    assert bad_delete_reaction_response.json()["detail"] == (
        "Reaction not found or access denied."
    )


@pytest.mark.anyio
async def test_comment_and_reaction_access_control(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    # Create two test users and log in
    user1 = await create_test_user(
        client,
        username="user1",
        email="user1@example.com",
        password="password123",
    )
    user2 = await create_test_user(
        client,
        username="user2",
        email="user2@example.com",
        password="password123",
    )
    # Login as user1
    token1 = await login_user(client, user1["username"], "password123")
    headers1 = auth_header(token1["access_token"])

    # Create a collection for user1
    collection_response = await client.post(
        "/api/collections",
        json={"name": "User1 Collection", "description": "A test collection."},
        headers=headers1,
    )

    # Upload media to the collection
    media_response = await client.post(
        "/api/media",
        params={"collection_id": collection_response.json()["id"]},
        files=[
            ("files", ("photo1.jpg", b"fake-image-data", "image/jpeg")),
        ],
        headers=headers1,
    )

    # Login as user2
    token2 = await login_user(client, user2["username"], "password123")
    headers2 = auth_header(token2["access_token"])

    # Assert that user2 cannot comment on user1's media
    media_id = media_response.json()[0]["id"]
    comment_response = await client.post(
        f"/api/media/comment/{media_id}",
        json={"content": "This is a test comment."},
        headers=headers2,
    )
    assert comment_response.status_code == 400
    assert comment_response.json()["detail"] == "Media not found or access denied."

    # Assert that user2 cannot react to user1's media
    reaction_response = await client.post(
        f"/api/media/react/{media_id}",
        json={"type": "like"},
        headers=headers2,
    )
    assert reaction_response.status_code == 400
    assert reaction_response.json()["detail"] == "Media not found or access denied."

    # Add user2 to the collection and verify only the comment author can delete.
    db_session.add(
        UserCollection(
            user_id=user2["id"],
            collection_id=collection_response.json()["id"],
            user_role=UserCollectionRole.CONTRIBUTOR,
        )
    )
    await db_session.commit()

    comment_response = await client.post(
        f"/api/media/comment/{media_id}",
        json={"content": "Only I should be able to delete this."},
        headers=headers1,
    )
    assert comment_response.status_code == 201
    details_response = await client.get(f"/api/media/{media_id}", headers=headers1)
    comment_id = details_response.json()["comments"][0]["id"]

    member_delete_response = await client.delete(
        f"/api/media/comment/{comment_id}", headers=headers2
    )
    assert member_delete_response.status_code == 400
    assert member_delete_response.json()["detail"] == (
        "Comment not found or access denied."
    )

    author_delete_response = await client.delete(
        f"/api/media/comment/{comment_id}", headers=headers1
    )
    assert author_delete_response.status_code == 204
