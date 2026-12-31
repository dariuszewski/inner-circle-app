// Selects jsdom because this page uses routing, dialogs, and file inputs.
// @vitest-environment jsdom

import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
// Provides in-memory routing so useParams and useNavigate work without a browser.
import { MemoryRouter, Route, Routes } from "react-router";
// Imports Vitest lifecycle, assertion, mock, and test helpers.
import { afterEach, beforeEach, expect, test, vi } from "vitest";

// Imports the deletion function that the page calls through the collection API.
import { deleteCollection } from "@/api/collection";
// Imports upload and deletion functions used by the media interactions.
import { deleteMedia, uploadMedia } from "@/api/media";
// Imports the collection data hook so its loading state can be controlled.
import { useCollection } from "@/hooks/useCollection";
// Imports the page whose orchestration behavior is under test.
import CollectionPage from "@/pages/CollectionPage";
// Imports the authentication hook used for tokens, roles, and ownership.
import { useAuth } from "@/providers/useAuth";
// Imports TypeScript types that describe the page's collection fixtures.
import type {
  CollectionDetailedRetrieve,
  MediaRetrieve,
} from "@/types/collectionResponse";
// Imports the private user shape returned by the authentication context.
import type { UserResponsePrivate } from "@/types/userResponse";

// Replaces collection API calls while preserving the page's control flow.
vi.mock("@/api/collection", () => ({
  // Every exported API operation is a configurable spy.
  deleteCollection: vi.fn(),
  leaveCollection: vi.fn(),
  updateCollection: vi.fn(),
}));

// Replaces media API calls so no real request or storage operation occurs.
vi.mock("@/api/media", () => ({
  deleteMedia: vi.fn(),
  deleteMediaBulk: vi.fn(),
  downloadMediaBulk: vi.fn(),
  uploadMedia: vi.fn(),
}));

// Replaces the data hook so loading, success, and error states are immediate.
vi.mock("@/hooks/useCollection", () => ({
  useCollection: vi.fn(),
}));

// Replaces authentication so each test starts as a known logged-in user.
vi.mock("@/providers/useAuth", () => ({
  useAuth: vi.fn(),
}));

// Exposes page callbacks as buttons so the suite focuses on orchestration.
vi.mock("@/components/collection/CollectionMenu", () => ({
  default: ({
    onAddMedia,
    onDelete,
  }: {
    onAddMedia: () => void;
    onDelete: () => void;
  }) => (
    <>
      {/* Exposes the hidden file dialog action as a simple test button. */}
      <button onClick={onAddMedia}>Add media</button>
      {/* Exposes the collection-level destructive action. */}
      <button onClick={onDelete}>Delete collection</button>
    </>
  ),
}));

// Replaces each media tile with a button that opens the page's gallery state.
vi.mock("@/components/collection/CollectionItem", () => ({
  default: ({ alt, onClick }: { alt: string; onClick: () => void }) => (
    <button onClick={onClick}>{alt}</button>
  ),
}));

// Replaces unrelated member presentation with a stable placeholder.
vi.mock("@/components/collection/MembersSummary", () => ({
  default: () => <div>Members summary</div>,
}));

// Removes filter UI because filtering behavior is covered in component tests.
vi.mock("@/components/collection/MediaFilterBar", () => ({
  default: () => null,
}));

// Replaces the gallery with a button that forwards the active item to onDelete.
vi.mock("@/components/mediaViewer/MediaGalleryViewer", () => ({
  default: ({
    activeIndex,
    media,
    onDelete,
  }: {
    activeIndex: number | null;
    media: MediaRetrieve[];
    onDelete: (item: MediaRetrieve) => void;
  }) =>
    // The real gallery does not display media-delete controls while closed.
    activeIndex === null ? null : (
      <button onClick={() => onDelete(media[activeIndex])}>Delete media</button>
    ),
}));

// Other dialogs are covered separately and are not needed for these page flows.
vi.mock("@/components/collection/EditCollectionDialog", () => ({
  // Returns no edit UI when this page opens the edit state.
  default: () => null,
}));

// Returns no invitation UI because this suite does not test invitations.
vi.mock("@/components/collection/InviteDialog", () => ({
  default: () => null,
}));

// Defines the authenticated owner used by role and permission checks.
const user: UserResponsePrivate = {
  id: 7,
  username: "owner",
  email: "owner@example.test",
  is_verified: true,
  user_role: "contributor",
  created_at: "2026-01-01T00:00:00Z",
  profile_image_url: null,
};

// Defines the only media item needed for upload and deletion assertions.
const media: MediaRetrieve = {
  id: 11,
  file_path: "image.jpg",
  media_type: "image",
  collection_id: 3,
  uploaded_at: "2026-01-01T12:00:00Z",
  uploaded_by: null,
  media_url: "/api/media/11",
  thumbnail_url: "/api/media/11/thumbnail",
};

// Defines a collection owned by the authenticated test user.
const collection: CollectionDetailedRetrieve = {
  id: 3,
  name: "Summer memories",
  description: "Friends and family",
  created_at: "2026-01-01T00:00:00Z",
  number_members: 1,
  number_items: 1,
  cover_image: null,
  created_by_id: user.id,
  created_by: {
    id: user.id,
    username: user.username,
    created_at: user.created_at,
    profile_image_url: null,
  },
  current_user_role: "moderator",
  members_count: 1,
  members: [
    {
      id: user.id,
      username: user.username,
      created_at: user.created_at,
      profile_image_url: null,
      user_role: "moderator",
    },
  ],
  media: [media],
};

// Records collection refreshes and provides an asynchronous resolved result.
const refetch = vi.fn<() => Promise<void>>();

// Runs before every test to establish the same authenticated, loaded page.
beforeEach(() => {
  // Makes the page authenticated and eligible for moderator/owner actions.
  vi.mocked(useAuth).mockReturnValue({
    user,
    accessToken: "access-token",
    isLoading: false,
    loginUser: vi.fn(),
    logoutUser: vi.fn(),
    updateAccessToken: vi.fn(),
    updateUser: vi.fn(),
  });

  // Most tests start from a successfully loaded collection.
  vi.mocked(useCollection).mockReturnValue({
    data: collection,
    isLoading: false,
    error: null,
    refetch,
  });
  // Makes refetch resolve like a completed successful request.
  refetch.mockResolvedValue();
});

// Runs after every test to isolate DOM and mock-call state.
afterEach(() => {
  // Removes rendered dialogs and page elements from jsdom.
  cleanup();
  // Clears API, hook, and action call histories.
  vi.clearAllMocks();
});

// Renders the page at a real collection route and exposes destination state.
function renderCollectionPage() {
  // Starts at a route that provides collectionId to useParams.
  return render(
    <MemoryRouter initialEntries={["/collections/3"]}>
      <Routes>
        {/* Renders CollectionPage with the current route parameter. */}
        <Route path="/collections/:collectionId" element={<CollectionPage />} />
        {/* Provides a destination for successful delete navigation. */}
        <Route path="/collections" element={<h1>Collections page</h1>} />
      </Routes>
    </MemoryRouter>,
  );
}

// Defines the loading-state and fetch-error-state behavior in one test.
test("renders loading and API error states", () => {
  // The hook controls the loading state; the page should not render partial data.
  vi.mocked(useCollection).mockReturnValue({
    data: null,
    isLoading: true,
    error: null,
    refetch,
  });
  // Renders the first hook state, where no collection data exists yet.
  const { unmount } = renderCollectionPage();

  // Confirms that MUI's progress indicator is displayed while loading.
  expect(screen.getByRole("progressbar")).toBeTruthy();
  // Confirms that the collection content is withheld during loading.
  expect(screen.queryByText("Summer memories")).toBeNull();

  // Removes the loading render before changing to the error render.
  unmount();

  // A failed hook request is presented directly to the user.
  vi.mocked(useCollection).mockReturnValue({
    data: null,
    isLoading: false,
    error: "Network unavailable",
    refetch,
  });
  // Renders the page again using the next hook value.
  renderCollectionPage();

  // Confirms that the backend error text reaches the visible page.
  expect(
    screen.getByText("Failed to load collection: Network unavailable"),
  ).toBeTruthy();
});

// Defines the file-selection, upload, feedback, and refresh workflow.
test("uploads selected files and refreshes the collection", async () => {
  // Makes the upload endpoint return one uploaded item.
  vi.mocked(uploadMedia).mockResolvedValue([{}]);
  // Retains the rendered container so the hidden file input can be selected.
  const { container } = renderCollectionPage();

  // Creates a browser File equivalent to one chosen by the user.
  const file = new File(["image"], "photo.jpg", { type: "image/jpeg" });
  // Locates the page's hidden file input because it has no accessible label.
  const fileInput = container.querySelector(
    'input[type="file"]',
  ) as HTMLInputElement;

  // Selects a browser File as if the user completed the hidden file dialog.
  fireEvent.change(fileInput, { target: { files: [file] } });

  // Waits for the asynchronous upload and refetch to complete.
  await waitFor(() => {
    // Confirms the route ID, selected file, and auth token reach the API.
    expect(uploadMedia).toHaveBeenCalledWith({
      collectionId: "3",
      files: [file],
      accessToken: "access-token",
    });
    // Confirms that collection data is reloaded after a successful upload.
    expect(refetch).toHaveBeenCalledOnce();
  });

  // Confirms that singular file-count feedback is shown to the user.
  expect(await screen.findByText("1 file uploaded successfully")).toBeTruthy();
  // Confirms the file input is cleared so the same file can be selected again.
  expect(fileInput.value).toBe("");
});

// Defines the media-level confirmation and deletion workflow.
test("confirms and deletes media before refreshing", async () => {
  // Makes the delete request resolve successfully.
  vi.mocked(deleteMedia).mockResolvedValue();
  // Renders the page with one available media item.
  renderCollectionPage();

  // Opens the gallery, which exposes the media-level delete callback.
  fireEvent.click(screen.getByRole("button", { name: "Collection media 11" }));
  // Opens the page's media-deletion confirmation through the gallery callback.
  fireEvent.click(screen.getByRole("button", { name: "Delete media" }));

  // Verifies that opening the destructive action still requires confirmation.
  expect(screen.getByText("Delete this media?")).toBeTruthy();
  // Confirms the destructive action in the dialog.
  fireEvent.click(screen.getByRole("button", { name: "Delete permanently" }));

  // Waits for deletion and the subsequent collection refresh.
  await waitFor(() => {
    // Confirms the exact media ID and token sent to the API.
    expect(deleteMedia).toHaveBeenCalledWith({
      mediaId: 11,
      accessToken: "access-token",
    });
    // Confirms the gallery data is refreshed after deletion.
    expect(refetch).toHaveBeenCalledOnce();
  });

  // Confirms the user receives successful deletion feedback.
  expect(await screen.findByText("Media deleted permanently.")).toBeTruthy();
});

// Defines owner-only deletion and navigation away from the removed page.
test("deletes an owned collection and returns to the collection list", async () => {
  // Makes the collection-level delete request resolve successfully.
  vi.mocked(deleteCollection).mockResolvedValue();
  // Renders the owned collection at its parameterized route.
  renderCollectionPage();

  // Opens the page-level destructive action supplied by CollectionMenu.
  fireEvent.click(screen.getByRole("button", { name: "Delete collection" }));
  // Confirms that the destructive action requires an explicit dialog step.
  expect(screen.getByText("Delete this collection?")).toBeTruthy();

  // Confirms the action and waits for the API call before navigation.
  fireEvent.click(screen.getByRole("button", { name: "Delete permanently" }));

  // Waits for both the API call and the resulting route transition.
  await waitFor(() => {
    // Confirms the route parameter and authenticated token reach the API.
    expect(deleteCollection).toHaveBeenCalledWith({
      collectionId: "3",
      accessToken: "access-token",
    });
    // Confirms the page navigated to the collection-list destination.
    expect(
      screen.getByRole("heading", { name: "Collections page" }),
    ).toBeTruthy();
  });
});
