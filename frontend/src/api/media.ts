import type {
  MediaRetrieveDetailed,
  ReactionType,
} from "@/types/collectionResponse";

import api from "./client";

export async function getMediaDetails({
  mediaId,
  accessToken,
  signal,
}: {
  mediaId: number;
  accessToken: string;
  signal?: AbortSignal;
}) {
  return api.get<MediaRetrieveDetailed>(`/api/media/${mediaId}`, {
    token: accessToken,
    signal,
  });
}

export async function createMediaComment({
  mediaId,
  content,
  accessToken,
}: {
  mediaId: number;
  content: string;
  accessToken: string;
}) {
  await api.post(`/api/media/comment/${mediaId}`, {
    token: accessToken,
    body: { content },
  });
}

export async function deleteMediaComment({
  commentId,
  accessToken,
}: {
  commentId: number;
  accessToken: string;
}) {
  await api.delete(`/api/media/comment/${commentId}`, { token: accessToken });
}

export async function createMediaReaction({
  mediaId,
  type,
  accessToken,
}: {
  mediaId: number;
  type: ReactionType;
  accessToken: string;
}) {
  await api.post(`/api/media/react/${mediaId}`, {
    token: accessToken,
    body: { type },
  });
}

export async function deleteMediaReaction({
  mediaId,
  accessToken,
}: {
  mediaId: number;
  accessToken: string;
}) {
  await api.delete(`/api/media/react/${mediaId}`, { token: accessToken });
}

type UploadLimitResponse = {
  max_upload_size_bytes: number;
};

let uploadLimitPromise: Promise<UploadLimitResponse> | null = null;

function getUploadLimit(): Promise<UploadLimitResponse> {
  uploadLimitPromise ??= api.get<UploadLimitResponse>("/api/upload-limit");
  return uploadLimitPromise;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) {
    return `${Math.ceil(bytes / 1024)} KB`;
  }
  return `${Number((bytes / (1024 * 1024)).toFixed(1))} MB`;
}

export async function uploadMedia({
  collectionId,
  files,
  accessToken,
}: {
  collectionId: string | number;
  files: File[];
  accessToken: string;
}) {
  const { max_upload_size_bytes } = await getUploadLimit();
  const oversizedFile = files.find((file) => file.size > max_upload_size_bytes);

  if (oversizedFile) {
    throw new Error(
      `${oversizedFile.name} exceeds the ${formatBytes(max_upload_size_bytes)} limit.`,
    );
  }

  const formData = new FormData();

  for (const file of files) {
    formData.append("files", file);
  }

  return api.post<unknown[]>("/api/media", {
    token: accessToken,
    params: { collection_id: collectionId },
    body: formData,
  });
}

export async function deleteMedia({
  mediaId,
  accessToken,
}: {
  mediaId: number;
  accessToken: string;
}) {
  await api.delete(`/api/media/${mediaId}`, { token: accessToken });
}

export async function deleteMediaBulk({
  collectionId,
  mediaIds,
  accessToken,
}: {
  collectionId: string | number;
  mediaIds: number[];
  accessToken: string;
}) {
  return api.delete<{
    detail: string;
  }>("/api/media/bulk", {
    token: accessToken,
    body: { collection_id: Number(collectionId), media_ids: mediaIds },
  });
}

export async function downloadMediaBulk({
  collectionId,
  mediaIds,
  accessToken,
}: {
  collectionId: string | number;
  mediaIds: number[];
  accessToken: string;
}) {
  const response = await fetch("/api/media/bulk-media-object", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      collection_id: Number(collectionId),
      media_ids: mediaIds,
    }),
  });

  if (!response.ok) {
    throw new Error("Failed to download selected media.");
  }

  return response.blob();
}

export async function fetchBlob(
  url: string,
  accessToken: string,
  signal?: AbortSignal,
): Promise<Blob> {
  const response = await fetch(url, {
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
    signal: signal,
  });

  if (!response.ok) {
    throw new Error(`Failed to load media: ${response.status}`);
  }
  return response.blob();
}
