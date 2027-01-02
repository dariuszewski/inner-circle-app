// @vitest-environment jsdom

import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, expect, test, vi } from "vitest";

import GroupChatPreviewPage from "@/pages/GroupChatPreviewPage";

const members = ["Alice", "Bob", "Carol"].map((username, index) => ({
  id: index + 1,
  username,
  created_at: "2026-01-01",
  profile_image_url: null,
  user_role: "contributor",
}));

vi.mock("@/providers/useAuth", () => ({
  useAuth: () => ({ user: members[0], accessToken: "token" }),
}));

vi.mock("@/hooks/useProtectedMedia", () => ({
  useProtectedMedia: () => null,
}));

vi.mock("@/api/chat", () => ({
  getChatMessages: vi.fn(async () => ({
    messages: ["Bob", "Carol", "Alice"].map((username, index) => ({
      id: index + 1,
      chat_id: 1,
      sender_id: username === "Alice" ? 1 : index + 2,
      sender_username: username,
      sender_profile_image_url: null,
      content: "Hi",
      created_at: "2026-01-01T12:00:00Z",
    })),
    has_more: false,
    can_send: true,
  })),
  markChatRead: vi.fn(async () => {}),
}));

vi.mock("@/hooks/useCollection", () => ({
  useCollection: () => ({
    data: { id: 7, name: "Holiday", members_count: 3, members },
    isLoading: false,
  }),
}));

afterEach(cleanup);

test("names each sender in a collection's group chat", async () => {
  render(
    <MemoryRouter initialEntries={["/chat/collection/7"]}>
      <Routes>
        <Route
          path="/chat/collection/:collectionId"
          element={<GroupChatPreviewPage />}
        />
      </Routes>
    </MemoryRouter>,
  );

  expect(screen.getByRole("heading", { name: "Holiday" })).toBeTruthy();
  expect(await screen.findByText(/^Bob -/)).toBeTruthy();
  expect(screen.getByText(/^Carol -/)).toBeTruthy();
  expect(screen.getByText(/^You -/)).toBeTruthy();
});
