// Selects jsdom because the hook creates and revokes browser object URLs.
// @vitest-environment jsdom

import { cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { fetchBlob } from "@/api/media";
import { useProtectedMediaState } from "@/hooks/useProtectedMedia";
import { useAuth } from "@/providers/useAuth";
import type { UserResponsePrivate } from "@/types/userResponse";

// Replaces the network-level function so tests can control returned blobs.
vi.mock("@/api/media", () => ({
  fetchBlob: vi.fn(),
}));

// Replaces the authentication hook to avoid requiring a real AuthProvider.
vi.mock("@/providers/useAuth", () => ({
  useAuth: vi.fn(),
}));

// Defines the authenticated user from which the hook builds its cache key.
const user: UserResponsePrivate = {
  id: 7,
  username: "test-user",
  email: "test@example.test",
  is_verified: true,
  user_role: "contributor",
  created_at: "2026-01-01T00:00:00Z",
  profile_image_url: null,
};

// Records browser object-URL creation and cleanup without using real blob URLs.
const createObjectURL = vi.fn<(blob: Blob) => string>();
const revokeObjectURL = vi.fn<(url: string) => void>();

// Runs before every test and establishes a predictable browser/auth state.
beforeEach(() => {
  // Every test starts authenticated unless a specific case changes the mock.
  vi.mocked(useAuth).mockReturnValue({
    user,
    accessToken: "access-token",
    isLoading: false,
    loginUser: vi.fn(),
    logoutUser: vi.fn(),
    updateAccessToken: vi.fn(),
    updateUser: vi.fn(),
  });

  // Replaces the static URL methods used by the hook.
  // The URL class itself is not needed because this test does not build URLs.
  vi.stubGlobal("URL", {
    createObjectURL,
    revokeObjectURL,
  });
});

// Unmounts hooks and removes mocks after each test to prevent shared state.
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

// Defines behavior when the hook cannot authorize a protected request.
test("reports an error without fetching when access is unavailable", () => {
  // Overrides the authenticated default with a missing access token.
  vi.mocked(useAuth).mockReturnValue({
    user,
    accessToken: null,
    isLoading: false,
    loginUser: vi.fn(),
    logoutUser: vi.fn(),
    updateAccessToken: vi.fn(),
    updateUser: vi.fn(),
  });

  // Renders the hook directly without needing a React component.
  const { result } = renderHook(() =>
    useProtectedMediaState("/api/media/no-access"),
  );

  // Verifies the initial synchronous result returned to consuming components.
  expect(result.current).toEqual({
    url: null,
    isLoading: false,
    hasError: true,
  });
  // Verifies that an unauthorized request is never sent.
  expect(fetchBlob).not.toHaveBeenCalled();
});

// Defines the normal asynchronous loading flow.
test("loads protected media and returns its object URL", async () => {
  // Defines the binary data returned by the mocked authenticated request.
  const blob = new Blob(["image"], { type: "image/png" });
  vi.mocked(fetchBlob).mockResolvedValue(blob);
  // Defines the browser URL assigned to that blob.
  createObjectURL.mockReturnValue("blob:loaded-image");

  // Disables caching so this test can verify cleanup-friendly temporary media.
  const { result } = renderHook(() =>
    useProtectedMediaState("/api/media/success", false),
  );

  // Loading starts true before the asynchronous request completes.
  expect(result.current.isLoading).toBe(true);

  // Waits for the effect and promise to finish instead of asserting too early.
  await waitFor(() => {
    expect(result.current.url).toBe("blob:loaded-image");
    expect(result.current.isLoading).toBe(false);
  });

  // Verifies authentication and cancellation support passed to fetchBlob.
  expect(fetchBlob).toHaveBeenCalledWith(
    "/api/media/success",
    "access-token",
    expect.any(AbortSignal),
  );
  // Verifies that the downloaded blob was converted into a displayable URL.
  expect(createObjectURL).toHaveBeenCalledWith(blob);
});

// Defines how network/API failures appear in hook state.
test("reports a failed protected-media request", async () => {
  // Makes the protected request reject instead of returning a blob.
  vi.mocked(fetchBlob).mockRejectedValue(new Error("Request failed"));

  // Uses a unique URL so this case cannot reuse another test's cache entry.
  const { result } = renderHook(() =>
    useProtectedMediaState("/api/media/failure", false),
  );

  // Waits until the effect's catch and finally blocks have updated state.
  await waitFor(() => {
    expect(result.current).toEqual({
      url: null,
      isLoading: false,
      hasError: true,
    });
  });

  // A failed request must not create an invalid object URL.
  expect(createObjectURL).not.toHaveBeenCalled();
});

// Defines the cache behavior shared by hooks with the same user and URL.
test("reuses a cached object URL without fetching again", async () => {
  vi.mocked(fetchBlob).mockResolvedValue(new Blob(["image"]));
  createObjectURL.mockReturnValue("blob:cached-image");

  // Mounts the first hook, which performs the request and populates the cache.
  const first = renderHook(() => useProtectedMediaState("/api/media/cached"));

  // Waits until the object URL has been cached.
  await waitFor(() => expect(first.result.current.url).not.toBeNull());
  // Cached URLs remain valid after unmount, unlike uncached temporary URLs.
  first.unmount();

  // Mounts another hook for the same user and media path.
  const second = renderHook(() => useProtectedMediaState("/api/media/cached"));

  // Verifies immediate cache reuse and that no loading state is shown.
  expect(second.result.current.url).toBe("blob:cached-image");
  expect(second.result.current.isLoading).toBe(false);
  // Verifies both hook instances together caused only one network request.
  expect(fetchBlob).toHaveBeenCalledOnce();
  expect(revokeObjectURL).not.toHaveBeenCalled();
});

// Defines cleanup for object URLs that should not be kept after unmount.
test("revokes an uncached object URL when unmounted", async () => {
  vi.mocked(fetchBlob).mockResolvedValue(new Blob(["image"]));
  createObjectURL.mockReturnValue("blob:temporary-image");

  const { result, unmount } = renderHook(() =>
    useProtectedMediaState("/api/media/temporary", false),
  );

  // Waits until the temporary URL is actually available for cleanup.
  await waitFor(() => expect(result.current.url).toBe("blob:temporary-image"));
  // Triggers the hook effect's returned cleanup function.
  unmount();

  // Verifies that uncached browser resources are released.
  expect(revokeObjectURL).toHaveBeenCalledWith("blob:temporary-image");
});
