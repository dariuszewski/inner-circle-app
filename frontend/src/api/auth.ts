import type { UserResponsePrivate } from "@/types/userResponse";

import api from "./client";

type LoginInput = {
  username: string;
  password: string;
};

type TokenResponse = {
  access_token: string;
  refresh_token: string;
  token_type: string;
};

type RegisterInput = {
  username: string;
  password: string;
  password2: string;
  email?: string;
};

type RegisterResponse = {
  detail: string;
};

export async function getCurrentUser(
  accessToken: string,
): Promise<UserResponsePrivate> {
  return api.get<UserResponsePrivate>("/api/users/me", {
    token: accessToken,
  });
}

export async function login({
  username,
  password,
}: LoginInput): Promise<TokenResponse> {
  // OAuth2 password flow expects a form-encoded body, not JSON
  return api.post<TokenResponse>("/api/users/token", {
    body: new URLSearchParams({ username, password }),
  });
}

export async function refreshAccessToken(
  refreshToken: string,
): Promise<TokenResponse> {
  return api.post<TokenResponse>("/api/users/refresh", {
    body: { refresh_token: refreshToken },
  });
}

export async function logout(refreshToken: string): Promise<void> {
  await api.post("/api/users/logout", {
    body: { refresh_token: refreshToken },
  });
}

export async function register({
  username,
  password,
  password2,
  email,
}: RegisterInput): Promise<RegisterResponse> {
  // input validation
  if (username.trim().length < 3) {
    throw new Error("Username is too short.");
  }

  if (username.trim().length > 30) {
    throw new Error("Username is too long.");
  }

  if (password !== password2) {
    throw new Error("Passwords do not match.");
  }

  return api.post<RegisterResponse>("/api/users/register", {
    body: { username, password, password2, email },
  });
}

export async function requestPasswordReset(
  email: string,
): Promise<RegisterResponse> {
  return api.post<RegisterResponse>("/api/users/reset-password", {
    body: { email },
  });
}

export async function confirmPasswordReset({
  token,
  password,
  password2,
}: {
  token: string;
  password: string;
  password2: string;
}): Promise<void> {
  if (password !== password2) {
    throw new Error("Passwords do not match.");
  }
  await api.post("/api/users/reset-password/confirm", {
    body: { token, password, password2 },
  });
}
