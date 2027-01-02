// @vitest-environment jsdom

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, expect, test, vi } from "vitest";

import { getUser } from "@/api/user";
import MembersDialog from "@/components/collection/MembersDialog";
import UploaderDetails from "@/components/mediaViewer/UploaderDetails";
import ChatPreviewPage from "@/pages/ChatPreviewPage";
import type { MediaRetrieve } from "@/types/collectionResponse";

vi.mock("@/hooks/useProtectedMedia", () => ({
  useProtectedMedia: () => null,
}));

vi.mock("@/providers/useAuth", () => ({
  useAuth: () => ({
    user: { id: 1, username: "Alice" },
    accessToken: "token",
  }),
}));

vi.mock("@/api/user", () => ({
  getUser: vi.fn(),
}));

vi.mock("@/api/chat", () => ({
  getChatMessages: vi.fn(async () => ({
    messages: [],
    has_more: false,
    can_send: true,
  })),
}));

const member = {
  id: 2,
  username: "Bob",
  created_at: "2026-01-01",
  profile_image_url: null,
  user_role: "contributor",
};

const media: MediaRetrieve = {
  id: 1,
  file_path: "photo.jpg",
  media_type: "image",
  collection_id: 1,
  uploaded_at: "2026-01-01",
  uploaded_by: member,
  media_url: "/media/1",
  thumbnail_url: "/media/1/thumbnail",
};

function renderShortcut(element: ReactNode) {
  render(
    <MemoryRouter initialEntries={["/collections/1"]}>
      <Routes>
        <Route path="/collections/1" element={element} />
        <Route path="/chat/:userId" element={<ChatPreviewPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

function renderDirectLink() {
  render(
    <MemoryRouter initialEntries={["/chat/2"]}>
      <Routes>
        <Route path="/chat/:userId" element={<ChatPreviewPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

afterEach(cleanup);

test("opens a member's chat preview from the members dialog", () => {
  renderShortcut(
    <MembersDialog open members={[member]} ownerId={null} onClose={vi.fn()} />,
  );

  fireEvent.click(screen.getByRole("button", { name: "Chat with Bob" }));
  expect(screen.getByRole("heading", { name: "Bob" })).toBeTruthy();
});

test("opens the uploader's chat preview from media details", () => {
  renderShortcut(<UploaderDetails media={media} />);

  fireEvent.click(screen.getByRole("button", { name: "Chat with Bob" }));
  expect(screen.getByRole("heading", { name: "Bob" })).toBeTruthy();
});

test("does not offer chat for a removed uploader", () => {
  renderShortcut(<UploaderDetails media={{ ...media, uploaded_by: null }} />);

  expect(screen.queryByRole("button", { name: /Chat with/ })).toBeNull();
});

test("does not offer chat with yourself", () => {
  renderShortcut(
    <MembersDialog
      open
      members={[{ ...member, id: 1, username: "Alice" }]}
      ownerId={null}
      onClose={vi.fn()}
    />,
  );

  expect(screen.queryByRole("button", { name: /Chat with/ })).toBeNull();
});

test("loads the recipient when a chat is opened by its address", async () => {
  vi.mocked(getUser).mockResolvedValue(member);
  renderDirectLink();

  expect(await screen.findByRole("heading", { name: "Bob" })).toBeTruthy();
  expect(getUser).toHaveBeenCalledWith("token", 2, expect.any(AbortSignal));
});

test("hides the conversation when the server refuses the recipient", async () => {
  vi.mocked(getUser).mockRejectedValue(new Error("Forbidden"));
  renderDirectLink();

  expect(await screen.findByText("This chat isn't available.")).toBeTruthy();
  expect(screen.queryByRole("list", { name: "Messages" })).toBeNull();
});
