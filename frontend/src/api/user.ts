import type { PaginatedResponse } from "@/types/collectionResponse";
import type {
  UserResponsePrivate,
  UserResponsePublic,
} from "@/types/userResponse";

import api from "./client";

// Backend maximum for per_page.
const USERS_PER_PAGE = 50;

export type VerificationRequestResponse = {
  detail: string;
};

export type UserUpdateRequestBody = {
  username: string;
  profile_image?: File;
};

export async function getAllUsers(
  accessToken: string,
  signal?: AbortSignal,
): Promise<UserResponsePublic[]> {
  const users: UserResponsePublic[] = [];
  let page = 1;
  let totalPages = 1;

  while (page <= totalPages) {
    const body = await api.get<PaginatedResponse<UserResponsePublic>>(
      "/api/users",
      {
        token: accessToken,
        params: { page, per_page: USERS_PER_PAGE },
        signal,
      },
    );
    users.push(...body.items);
    totalPages = body.total_pages;
    page += 1;
  }

  return users;
}

export async function getUser(
  accessToken: string,
  userId: number,
  signal?: AbortSignal,
): Promise<UserResponsePublic> {
  return api.get<UserResponsePublic>(`/api/users/${userId}`, {
    token: accessToken,
    signal,
  });
}

export async function requestAccountDeletion(
  accessToken: string,
): Promise<VerificationRequestResponse> {
  return api.post<VerificationRequestResponse>("/api/users/account-deletion", {
    token: accessToken,
  });
}

export async function updateUserRequest(
  accessToken: string,
  bodyData: UserUpdateRequestBody,
): Promise<UserResponsePrivate> {
  // validation
  if (bodyData.username.trim().length < 3) {
    throw new Error("Username is too short.");
  }
  if (bodyData.username.trim().length > 30) {
    throw new Error("Username is too long.");
  }
  const formData = new FormData();
  formData.append("username", bodyData.username);
  if (bodyData.profile_image) {
    formData.append("profile_image", bodyData.profile_image);
  }

  return api.patch<UserResponsePrivate>("/api/users/update", {
    token: accessToken,
    body: formData,
  });
}
