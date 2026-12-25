from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import (
    Collection,
    CollectionInvitation,
    Comment,
    Media,
    MediaType,
    Reaction,
    ReactionType,
    UserCollection,
    UserCollectionRole,
)
from routes import collections as collection_routes
from services.exceptions import CollectionMembershipChangedError
from tasks import storage as storage_tasks
from tests.conftest import (
    add_user_to_collection_members,
    auth_header,
    create_test_user,
    login_user,
)
from utils.invitations import hash_invitation_token


@pytest.fixture(autouse=True)
def stub_thumbnail_task(monkeypatch: pytest.MonkeyPatch) -> None:
    from routes import media as media_routes

    async def ignore_thumbnails(*_args: object, **_kwargs: object) -> None:
        return None

    monkeypatch.setattr(
        media_routes, "bulk_create_and_upload_thumbnails", ignore_thumbnails
    )


@pytest.mark.anyio
async def test_get_collections_and_filters(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    # Create a test users
    user_active = await create_test_user(
        client,
        username="active_user",
        email="active_user@example.com",
        password="StrongPass123!",
    )

    user_passive = await create_test_user(
        client,
        username="passive_user",
        email="passive_user@example.com",
        password="StrongPass123!",
    )

    # Login as the active user
    token = await login_user(client, user_active["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])

    # Create collections by active user
    collection1 = await client.post(
        "/api/collections", json={"name": "1st Collection"}, headers=headers
    )
    await client.post(
        "/api/collections", json={"name": "2nd Collection"}, headers=headers
    )

    # Add the passive user to collection1
    await add_user_to_collection_members(
        db_session, user_passive["id"], collection1.json()["id"]
    )

    # Assert that the active user can retrieve all collections
    response = await client.get("/api/collections", headers=headers)
    assert response.status_code == 200
    assert len(response.json()["items"]) == 2
    assert response.json()["total_items"] == 2

    # Assert that the active user can filter collections by name
    response = await client.get("/api/collections?text_query=1st", headers=headers)
    assert len(response.json()["items"]) == 1
    assert response.json()["total_items"] == 1

    # Assert that the active user can filter collections by member id
    response = await client.get(
        f"/api/collections?collection_members={user_passive['id']}", headers=headers
    )
    assert len(response.json()["items"]) == 1
    assert response.json()["total_items"] == 1

    # Assert that the active user can filter collections by name and member id
    response = await client.get(
        f"/api/collections?text_query=1st&collection_members={user_passive['id']}",
        headers=headers,
    )
    assert len(response.json()["items"]) == 1
    assert response.json()["total_items"] == 1


@pytest.mark.anyio
async def test_get_collection_media_counts(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    user = await create_test_user(
        client,
        username="counts_user",
        email="counts_user@example.com",
        password="StrongPass123!",
    )
    token = await login_user(client, user["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])

    collection = await client.post(
        "/api/collections", json={"name": "Counts"}, headers=headers
    )
    collection_id = collection.json()["id"]

    upload = await client.post(
        "/api/media",
        params={"collection_id": collection_id},
        files=[
            ("files", (f"photo{i}.jpg", b"fake-image-data", "image/jpeg"))
            for i in range(3)
        ],
        headers=headers,
    )
    assert upload.status_code == 201
    empty_id, liked_id, popular_id = sorted(item["id"] for item in upload.json())

    db_session.add_all(
        [
            Reaction(type=ReactionType.LIKE, media_id=liked_id, user_id=user["id"]),
            Reaction(type=ReactionType.LIKE, media_id=popular_id, user_id=user["id"]),
            Comment(content="Nice", media_id=popular_id, author_id=user["id"]),
        ]
    )
    await db_session.commit()

    response = await client.get(f"/api/collections/{collection_id}", headers=headers)
    assert response.status_code == 200
    stats = {item["id"]: item["popularity_score"] for item in response.json()["media"]}
    assert stats == {empty_id: 0, liked_id: 1, popular_id: 2}


@pytest.mark.anyio
async def test_create_collection(client: AsyncClient, db_session: AsyncSession) -> None:
    # Create a test user
    user = await create_test_user(
        client,
        username="test_user",
        email="test_user@example.com",
        password="StrongPass123!",
    )
    # Login as the test user
    token = await login_user(client, user["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])

    # Create a collection
    response = await client.post(
        "/api/collections", json={"name": "Test Collection"}, headers=headers
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Test Collection"

    collection_id = response.json()["id"]
    collection = await db_session.get(Collection, collection_id)
    assert collection is not None
    membership = await db_session.get(UserCollection, (user["id"], collection_id))
    assert membership is not None
    assert membership.user_role == UserCollectionRole.MODERATOR

    # assert collection is retrieved by id
    response = await client.get(f"/api/collections/{collection_id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Test Collection"


@pytest.mark.anyio
async def test_get_detailed_collection(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    # Create a test users
    user_active = await create_test_user(
        client,
        username="active_user",
        email="active_user@example.com",
        password="StrongPass123!",
    )

    user_passive = await create_test_user(
        client,
        username="passive_user",
        email="passive_user@example.com",
        password="StrongPass123!",
    )

    # Login as the active user
    token = await login_user(client, user_active["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])

    # Create a collection by active user
    collection_response = await client.post(
        "/api/collections", json={"name": "Test Collection"}, headers=headers
    )

    # Create media mocks
    media_response = await client.post(
        "/api/media",
        params={"collection_id": collection_response.json()["id"]},
        files=[
            ("files", ("photo1.jpg", b"fake-image-data", "image/jpeg")),
            ("files", ("photo2.png", b"more-fake-data", "image/png")),
        ],
        headers=headers,
    )

    # Set the cover image for the collection
    media_id = media_response.json()[0]["id"]
    await client.put(
        f"/api/collections/{collection_response.json()['id']}",
        json={"cover_image_id": media_id},
        headers=headers,
    )

    # Add the passive user to the collection members
    await add_user_to_collection_members(
        db_session, user_passive["id"], collection_response.json()["id"]
    )

    # get collection by id and assert the details
    response = await client.get(
        f"/api/collections/{collection_response.json()['id']}", headers=headers
    )
    assert response.status_code == 200

    assert response.json()["name"] == "Test Collection"
    assert response.json()["created_by"]["username"] == "active_user"
    assert response.json()["cover_image"]["id"] == media_id
    assert len(response.json()["members"]) == 2
    assert response.json()["members_count"] == 2
    assert len(response.json()["media"]) == 2
    assert response.json()["total_items"] == 2

    # Assert that pagination works correctly
    response = await client.get(
        f"/api/collections/{collection_response.json()['id']}?page=1&per_page=1",
        headers=headers,
    )
    assert response.status_code == 200
    assert len(response.json()["media"]) == 1
    assert response.json()["total_items"] == 2

    # Assert that the second page returns the second media item
    response = await client.get(
        f"/api/collections/{collection_response.json()['id']}?page=2&per_page=1",
        headers=headers,
    )
    assert response.status_code == 200
    assert len(response.json()["media"]) == 1

    # Assert that requesting a page beyond the available pages returns an empty list
    response = await client.get(
        f"/api/collections/{collection_response.json()['id']}?page=3&per_page=1",
        headers=headers,
    )
    assert response.status_code == 200
    assert len(response.json()["media"]) == 0

    # Assert that requesting bad collection returns 400
    response = await client.get("/api/collections/9999", headers=headers)
    assert response.status_code == 400

    # Assert that updating a missing collection returns 404
    response = await client.put(
        "/api/collections/9999", json={"name": "Updated Name"}, headers=headers
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Collection not found."


@pytest.mark.anyio
async def test_collection_update_requires_moderator_membership(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    owner = await create_test_user(
        client,
        username="collection_author",
        email="collection_author@example.com",
        password="StrongPass123!",
    )
    moderator = await create_test_user(
        client,
        username="collection_moderator",
        email="collection_moderator@example.com",
        password="StrongPass123!",
    )
    owner_token = await login_user(client, owner["username"], "StrongPass123!")
    moderator_token = await login_user(client, moderator["username"], "StrongPass123!")
    owner_headers = auth_header(owner_token["access_token"])
    moderator_headers = auth_header(moderator_token["access_token"])
    collection = await client.post(
        "/api/collections", json={"name": "Original"}, headers=owner_headers
    )
    collection_id = collection.json()["id"]
    owner_membership = await db_session.get(
        UserCollection, (owner["id"], collection_id)
    )
    assert owner_membership is not None
    assert owner_membership.user_role == UserCollectionRole.MODERATOR
    owner_membership.user_role = UserCollectionRole.CONTRIBUTOR
    db_session.add(
        UserCollection(
            user_id=moderator["id"],
            collection_id=collection_id,
            user_role=UserCollectionRole.MODERATOR,
        )
    )
    await db_session.commit()

    upload = await client.post(
        "/api/media",
        params={"collection_id": collection_id},
        files=[("files", ("photo.jpg", b"fake-image-data", "image/jpeg"))],
        headers=moderator_headers,
    )
    assert upload.status_code == 201
    media_id = upload.json()[0]["id"]
    response = await client.put(
        f"/api/collections/{collection_id}",
        json={"name": "Updated", "cover_image_id": media_id},
        headers=moderator_headers,
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Updated"
    assert response.json()["cover_image"]["id"] == media_id

    details = await client.get(
        f"/api/collections/{collection_id}", headers=moderator_headers
    )
    assert details.json()["current_user_role"] == "moderator"
    assert details.json()["created_by_id"] == owner["id"]

    response = await client.put(
        f"/api/collections/{collection_id}",
        json={"description": None, "cover_image_id": None},
        headers=moderator_headers,
    )
    assert response.status_code == 200
    assert response.json()["description"] is None
    assert response.json()["cover_image"] is None

    response = await client.put(
        f"/api/collections/{collection_id}",
        json={"cover_image_id": media_id + 1},
        headers=moderator_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Cover image must belong to this collection."

    response = await client.put(
        f"/api/collections/{collection_id}",
        json={"name": "Forbidden"},
        headers=owner_headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Access denied."
    await db_session.delete(owner_membership)
    await db_session.commit()
    response = await client.put(
        f"/api/collections/{collection_id}",
        json={"name": "Forbidden"},
        headers=owner_headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Access denied."


@pytest.mark.anyio
async def test_invitation_acceptance_leave_collection(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    # Create a test users
    owner = await create_test_user(
        client,
        username="active_user",
        email="active_user@example.com",
        password="StrongPass123!",
    )

    user = await create_test_user(
        client,
        username="passive_user",
        email="passive_user@example.com",
        password="StrongPass123!",
    )

    # Login as the active user
    token = await login_user(client, owner["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])

    # Create a collection by active user
    collection_response = await client.post(
        "/api/collections", json={"name": "Test Collection"}, headers=headers
    )

    # Create invitation for the passive user
    invitation_response = await client.post(
        f"/api/collections/create-invitation/{collection_response.json()['id']}",
        headers=headers,
    )

    # Login as the passive user
    token = await login_user(client, user["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])

    # Accept the invitation
    response = await client.put(
        f"/api/collections/accept-invitation/{
            invitation_response.json()['invitation_token']
        }",
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Invitation accepted successfully."

    # Assert that the passive user is now a member of the collection
    response = await client.get(
        f"/api/collections/{collection_response.json()['id']}", headers=headers
    )
    assert response.status_code == 200
    assert len(response.json()["members"]) == 2

    # Assert that the passive user can create an invitation link
    response = await client.post(
        f"/api/collections/create-invitation/{collection_response.json()['id']}",
        headers=headers,
    )
    assert response.status_code == 201

    # Leave the collection
    response = await client.delete(
        f"/api/collections/leave-collection/{collection_response.json()['id']}",
        headers=headers,
    )
    assert response.status_code == 200

    # Assert that the passive user is no longer a member of the collection
    response = await client.get(
        f"/api/collections/{collection_response.json()['id']}", headers=headers
    )
    assert response.status_code == 400

    # Assert that the passive user cannot leave the collection again
    response = await client.delete(
        f"/api/collections/leave-collection/{collection_response.json()['id']}",
        headers=headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Access denied."

    # Assert that leaving a missing collection returns 404
    response = await client.delete(
        "/api/collections/leave-collection/9999",
        headers=headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Collection not found."

    # Assert that the passive user cannot create an invitation link after leaving
    response = await client.post(
        f"/api/collections/create-invitation/{collection_response.json()['id']}",
        headers=headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Access denied."


@pytest.mark.anyio
async def test_invitation_can_be_shared_and_reused_by_same_user(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    owner = await create_test_user(
        client,
        username="shared_invite_owner",
        email="shared_invite_owner@example.com",
        password="StrongPass123!",
    )
    first_guest = await create_test_user(
        client,
        username="shared_invite_first",
        email="shared_invite_first@example.com",
        password="StrongPass123!",
    )
    second_guest = await create_test_user(
        client,
        username="shared_invite_second",
        email="shared_invite_second@example.com",
        password="StrongPass123!",
    )
    owner_token = await login_user(client, owner["username"], "StrongPass123!")
    collection_response = await client.post(
        "/api/collections",
        json={"name": "Shared invitation"},
        headers=auth_header(owner_token["access_token"]),
    )
    collection_id = collection_response.json()["id"]
    invitation_response = await client.post(
        f"/api/collections/create-invitation/{collection_id}",
        headers=auth_header(owner_token["access_token"]),
    )
    invitation_token = invitation_response.json()["invitation_token"]

    for guest in (first_guest, second_guest):
        guest_token = await login_user(client, guest["username"], "StrongPass123!")
        response = await client.put(
            f"/api/collections/accept-invitation/{invitation_token}",
            headers=auth_header(guest_token["access_token"]),
        )
        assert response.status_code == 200

    first_guest_token = await login_user(
        client, first_guest["username"], "StrongPass123!"
    )
    response = await client.put(
        f"/api/collections/accept-invitation/{invitation_token}",
        headers=auth_header(first_guest_token["access_token"]),
    )
    assert response.status_code == 200

    memberships = (
        await db_session.scalars(
            select(UserCollection).where(UserCollection.collection_id == collection_id)
        )
    ).all()
    assert {membership.user_id for membership in memberships} == {
        owner["id"],
        first_guest["id"],
        second_guest["id"],
    }


@pytest.mark.anyio
async def test_leave_collection_with_multiple_other_members(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await create_test_user(
        client,
        username="leaving_member",
        email="leaving_member@example.com",
        password="StrongPass123!",
    )
    token = await login_user(client, user["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])
    collection = await client.post(
        "/api/collections", json={"name": "Shared"}, headers=headers
    )
    collection_id = collection.json()["id"]
    member_ids = []
    for index in range(2):
        member = await create_test_user(
            client,
            username=f"other_member_{index}",
            email=f"other_member_{index}@example.com",
            password="StrongPass123!",
        )
        member_ids.append(member["id"])
        await add_user_to_collection_members(db_session, member["id"], collection_id)

    commit = AsyncMock(wraps=db_session.commit)
    monkeypatch.setattr(db_session, "commit", commit)
    response = await client.delete(
        f"/api/collections/leave-collection/{collection_id}", headers=headers
    )
    assert response.status_code == 200
    commit.assert_awaited_once()
    memberships = (
        await db_session.scalars(
            select(UserCollection).where(UserCollection.collection_id == collection_id)
        )
    ).all()
    assert {member.user_id for member in memberships} == set(member_ids)
    assert (
        sum(member.user_role == UserCollectionRole.MODERATOR for member in memberships)
        == 1
    )


@pytest.mark.anyio
async def test_leave_collection_maps_membership_change_to_conflict(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await create_test_user(
        client,
        username="conflict_user",
        email="conflict_user@example.com",
        password="StrongPass123!",
    )
    token = await login_user(client, user["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])

    async def raise_membership_changed(*_args: object, **_kwargs: object) -> list[str]:
        raise CollectionMembershipChangedError(123)

    monkeypatch.setattr(
        collection_routes.collections_service,
        "leave_collection_and_list_blob_names",
        raise_membership_changed,
    )

    response = await client.delete(
        "/api/collections/leave-collection/123", headers=headers
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Collection membership changed; please try again."
    )


@pytest.mark.anyio
async def test_leave_collection_deletes_storage_keys_in_background(
    client: AsyncClient,
    db_session: AsyncSession,
    mock_s3_client: AsyncMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = await create_test_user(
        client,
        username="blob_owner",
        email="blob_owner@example.com",
        password="StrongPass123!",
    )
    token = await login_user(client, user["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])
    collection = await client.post(
        "/api/collections", json={"name": "Blob collection"}, headers=headers
    )
    collection_id = collection.json()["id"]
    other_user = await create_test_user(
        client,
        username="remaining_member",
        email="remaining_member@example.com",
        password="StrongPass123!",
    )
    await add_user_to_collection_members(db_session, other_user["id"], collection_id)
    db_session.add(
        Media(
            collection_id=collection_id,
            uploaded_by_id=other_user["id"],
            file_path="remaining.jpg",
            media_type=MediaType.IMAGE,
        )
    )
    await db_session.commit()
    upload = await client.post(
        "/api/media",
        params={"collection_id": collection_id},
        files=[("files", ("photo.jpg", b"fake-image-data", "image/jpeg"))],
        headers=headers,
    )
    assert upload.status_code == 201
    blob_key = mock_s3_client.put_object.await_args.kwargs["Key"]
    mock_s3_client.delete_objects.return_value = {}

    async def fake_get_storage() -> AsyncGenerator[AsyncMock, None]:
        yield mock_s3_client

    monkeypatch.setattr(storage_tasks, "get_storage", fake_get_storage)
    response = await client.delete(
        f"/api/collections/leave-collection/{collection_id}",
        params={"keep_media": "false"},
        headers=headers,
    )

    assert response.status_code == 200
    assert mock_s3_client.delete_objects.await_count == 2
    mock_s3_client.delete_objects.assert_any_await(
        Bucket=storage_tasks.settings.storage_bucket_collections,
        Delete={"Objects": [{"Key": blob_key}]},
    )
    mock_s3_client.delete_objects.assert_any_await(
        Bucket=storage_tasks.settings.storage_bucket_thumbnails,
        Delete={"Objects": [{"Key": blob_key}]},
    )
    remaining = (
        await db_session.scalars(
            select(Media.file_path).where(Media.collection_id == collection_id)
        )
    ).all()
    assert remaining == ["remaining.jpg"]
    assert await db_session.get(Collection, collection_id) is not None


@pytest.mark.anyio
async def test_last_member_leaves_and_deletes_all_collection_blobs(
    client: AsyncClient,
    db_session: AsyncSession,
    mock_s3_client: AsyncMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = await create_test_user(
        client,
        username="last_member",
        email="last_member@example.com",
        password="StrongPass123!",
    )
    former_member = await create_test_user(
        client,
        username="former_member",
        email="former_member@example.com",
        password="StrongPass123!",
    )
    token = await login_user(client, user["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])
    collection = await client.post(
        "/api/collections", json={"name": "Last member"}, headers=headers
    )
    collection_id = collection.json()["id"]
    cover_media = Media(
        collection_id=collection_id,
        uploaded_by_id=user["id"],
        file_path="mine.jpg",
        media_type=MediaType.IMAGE,
    )
    db_session.add_all(
        [
            cover_media,
            Media(
                collection_id=collection_id,
                uploaded_by_id=former_member["id"],
                file_path="former.jpg",
                media_type=MediaType.IMAGE,
            ),
        ]
    )
    await db_session.flush()
    collection_record = await db_session.get(Collection, collection_id)
    assert collection_record is not None
    collection_record.cover_image_id = cover_media.id
    await db_session.commit()
    mock_s3_client.delete_objects.return_value = {}

    async def fake_get_storage() -> AsyncGenerator[AsyncMock, None]:
        yield mock_s3_client

    monkeypatch.setattr(storage_tasks, "get_storage", fake_get_storage)
    response = await client.delete(
        f"/api/collections/leave-collection/{collection_id}", headers=headers
    )

    assert response.status_code == 200
    assert await db_session.get(Collection, collection_id) is None
    assert mock_s3_client.delete_objects.await_count == 2
    deleted_keys = {
        call.kwargs["Bucket"]: {
            item["Key"] for item in call.kwargs["Delete"]["Objects"]
        }
        for call in mock_s3_client.delete_objects.await_args_list
    }
    expected_keys = {
        f"{collection_id}/mine.jpg",
        f"{collection_id}/former.jpg",
    }
    assert deleted_keys == {
        storage_tasks.settings.storage_bucket_collections: expected_keys,
        storage_tasks.settings.storage_bucket_thumbnails: expected_keys,
    }


@pytest.mark.anyio
async def test_only_collection_owner_can_delete_collection(
    client: AsyncClient,
    db_session: AsyncSession,
    mock_s3_client: AsyncMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = await create_test_user(
        client,
        username="delete_owner",
        email="delete_owner@example.com",
        password="StrongPass123!",
    )
    moderator = await create_test_user(
        client,
        username="delete_moderator",
        email="delete_moderator@example.com",
        password="StrongPass123!",
    )
    owner_token = await login_user(client, owner["username"], "StrongPass123!")
    moderator_token = await login_user(client, moderator["username"], "StrongPass123!")
    owner_headers = auth_header(owner_token["access_token"])
    moderator_headers = auth_header(moderator_token["access_token"])
    collection = await client.post(
        "/api/collections", json={"name": "Disband"}, headers=owner_headers
    )
    collection_id = collection.json()["id"]
    db_session.add_all(
        [
            UserCollection(
                user_id=moderator["id"],
                collection_id=collection_id,
                user_role=UserCollectionRole.MODERATOR,
            ),
            Media(
                collection_id=collection_id,
                uploaded_by_id=owner["id"],
                file_path="owner.jpg",
                media_type=MediaType.IMAGE,
            ),
        ]
    )
    await db_session.commit()
    mock_s3_client.delete_objects.return_value = {}

    async def fake_get_storage() -> AsyncGenerator[AsyncMock, None]:
        yield mock_s3_client

    monkeypatch.setattr(storage_tasks, "get_storage", fake_get_storage)
    response = await client.delete(
        f"/api/collections/delete-collection/{collection_id}",
        headers=moderator_headers,
    )
    assert response.status_code == 403
    assert await db_session.get(Collection, collection_id) is not None
    mock_s3_client.delete_objects.assert_not_awaited()

    response = await client.delete(
        "/api/collections/delete-collection/9999",
        headers=owner_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Collection not found."

    response = await client.delete(
        f"/api/collections/delete-collection/{collection_id}",
        headers=owner_headers,
    )
    assert response.status_code == 200
    assert await db_session.get(Collection, collection_id) is None
    assert mock_s3_client.delete_objects.await_count == 2
    mock_s3_client.delete_objects.assert_any_await(
        Bucket=storage_tasks.settings.storage_bucket_collections,
        Delete={"Objects": [{"Key": f"{collection_id}/owner.jpg"}]},
    )
    mock_s3_client.delete_objects.assert_any_await(
        Bucket=storage_tasks.settings.storage_bucket_thumbnails,
        Delete={"Objects": [{"Key": f"{collection_id}/owner.jpg"}]},
    )


@pytest.mark.anyio
async def test_bulk_delete_reports_storage_errors(
    mock_s3_client: AsyncMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_get_storage() -> AsyncGenerator[AsyncMock, None]:
        yield mock_s3_client

    monkeypatch.setattr(storage_tasks, "get_storage", fake_get_storage)
    await storage_tasks.bulk_delete_blobs_from_storage([])
    mock_s3_client.delete_objects.assert_not_awaited()

    mock_s3_client.delete_objects.return_value = {
        "Errors": [{"Key": "0", "Code": "AccessDenied"}]
    }
    with pytest.raises(RuntimeError, match="AccessDenied"):
        await storage_tasks.bulk_delete_blobs_from_storage(["0", "1"])

    mock_s3_client.delete_objects.assert_awaited_once_with(
        Bucket=storage_tasks.settings.storage_bucket_collections,
        Delete={"Objects": [{"Key": "0"}, {"Key": "1"}]},
    )


@pytest.mark.anyio
async def test_expired_invitation_link(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    # Create a test users
    owner = await create_test_user(
        client,
        username="active_user",
        email="active_user@example.com",
        password="StrongPass123!",
    )

    user = await create_test_user(
        client,
        username="passive_user",
        email="passive_user@example.com",
        password="StrongPass123!",
    )

    # Login as the active user
    token = await login_user(client, owner["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])

    # Create a collection by active user
    collection_response = await client.post(
        "/api/collections", json={"name": "Test Collection"}, headers=headers
    )

    # Create invitation for the passive user
    invitation_response = await client.post(
        f"/api/collections/create-invitation/{collection_response.json()['id']}",
        headers=headers,
    )

    # Expire the token
    invitation_query = await db_session.execute(
        select(CollectionInvitation).where(
            CollectionInvitation.token_hash
            == hash_invitation_token(invitation_response.json()["invitation_token"])
        )
    )
    invitation = invitation_query.scalar_one()
    invitation.valid_until = datetime.now(UTC) - timedelta(seconds=1)
    await db_session.commit()
    await db_session.refresh(invitation)

    # Login as the passive user
    token = await login_user(client, user["username"], "StrongPass123!")
    headers = auth_header(token["access_token"])

    # Attempt to accept the expired invitation
    response = await client.put(
        f"/api/collections/accept-invitation/{
            invitation_response.json()['invitation_token']
        }",
        headers=headers,
    )
    assert response.status_code == 400
