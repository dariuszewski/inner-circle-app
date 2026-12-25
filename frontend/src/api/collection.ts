import type { CollectionFilters } from "../types/collectionFilters";
import type {
  CollectionDetailedRetrieve,
  CollectionRetrieve,
  PaginatedResponse,
} from "../types/collectionResponse";
import type { MediaFilters } from "../types/mediaFilters";
import api, { type RequestOptions } from "./client";

type QueryParams = NonNullable<RequestOptions["params"]>;

type CreateCollectionRequest = {
  name: string;
  description?: string | null;
  accessToken?: string | null;
};

type GetCollectionRequest = {
  collectionId: string;
  accessToken: string;
  filters?: MediaFilters;
  signal?: AbortSignal | null;
};

type GetCollectionsRequest = {
  page: number;
  pageSize: number;
  accessToken: string;
  filters?: CollectionFilters;
  signal?: AbortSignal | null;
};

async function createCollection({
  name,
  description,
  accessToken,
}: CreateCollectionRequest) {
  if (name.length > 50) {
    throw new Error("Name must be at most 50 characters long.");
  }
  if (description && description.length > 300) {
    throw new Error("Description must be at most 300 characters long.");
  }

  return api.post("/api/collections", {
    token: accessToken ?? undefined,
    body: { name, description },
  });
}

async function getCollection({
  collectionId,
  accessToken,
  filters,
  signal,
}: GetCollectionRequest): Promise<CollectionDetailedRetrieve> {
  const params: QueryParams = {};
  if (filters) {
    params.sort_by = `${filters.order === "desc" ? "-" : ""}${filters.sort}`;
    // Local day boundaries, sent as UTC instants.
    if (filters.from) {
      params.uploaded_at_from = new Date(
        `${filters.from}T00:00:00`,
      ).toISOString();
    }
    if (filters.to) {
      params.uploaded_at_to = new Date(
        `${filters.to}T23:59:59.999`,
      ).toISOString();
    }
    params.authors = filters.authorIds;
    params.media_type = filters.mediaType || undefined;
  }

  return api.get<CollectionDetailedRetrieve>(
    `/api/collections/${collectionId}`,
    { token: accessToken, params, signal: signal ?? undefined },
  );
}

async function getCollections({
  page,
  pageSize,
  accessToken,
  filters,
  signal,
}: GetCollectionsRequest): Promise<PaginatedResponse<CollectionRetrieve>> {
  const params: QueryParams = { page, per_page: pageSize };
  if (filters) {
    params.sort_by = `${filters.order === "desc" ? "-" : ""}${filters.sort}`;
    // Local day boundaries, sent as UTC instants.
    if (filters.from) {
      params.created_at_from = new Date(
        `${filters.from}T00:00:00`,
      ).toISOString();
    }
    if (filters.to) {
      params.created_at_to = new Date(
        `${filters.to}T23:59:59.999`,
      ).toISOString();
    }
    params.text_query = filters.search.trim() || undefined;
    params.collection_members = filters.memberIds;
  }

  return api.get<PaginatedResponse<CollectionRetrieve>>("/api/collections", {
    token: accessToken,
    params,
    signal: signal ?? undefined,
  });
}

async function updateCollection({
  collectionId,
  name,
  description,
  coverImageId,
  accessToken,
}: {
  collectionId: number | string;
  name?: string;
  description?: string | null;
  coverImageId?: number;
  accessToken: string;
}): Promise<CollectionRetrieve> {
  if (name && name.length > 50) {
    throw new Error("Name must be at most 50 characters long.");
  }
  if (description && description.length > 300) {
    throw new Error("Description must be at most 300 characters long.");
  }

  return api.put<CollectionRetrieve>(`/api/collections/${collectionId}`, {
    token: accessToken,
    body: { name, description, cover_image_id: coverImageId },
  });
}

async function leaveCollection({
  collectionId,
  accessToken,
  keepMedia,
}: {
  collectionId: number | string;
  accessToken: string;
  keepMedia: boolean;
}): Promise<void> {
  await api.delete(`/api/collections/leave-collection/${collectionId}`, {
    token: accessToken,
    params: { keep_media: keepMedia },
  });
}

async function deleteCollection({
  collectionId,
  accessToken,
}: {
  collectionId: number | string;
  accessToken: string;
}): Promise<void> {
  await api.delete(`/api/collections/delete-collection/${collectionId}`, {
    token: accessToken,
  });
}

export {
  createCollection,
  deleteCollection,
  getCollection,
  getCollections,
  leaveCollection,
  updateCollection,
};
