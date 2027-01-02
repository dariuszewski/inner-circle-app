// @vitest-environment jsdom

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Outlet, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { getChatContacts } from "@/api/chat";
import ChatUsersButton from "@/components/chat/ChatUsersButton";
import ChatPreviewPage from "@/pages/ChatPreviewPage";

vi.mock("@/hooks/useProtectedMedia", () => ({
  useProtectedMedia: () => null,
}));

const user = {
  id: 1,
  username: "Alice",
  email: "alice@example.com",
  is_verified: true,
  user_role: "regular",
  created_at: "2026-01-01",
  profile_image_url: null,
};

vi.mock("@/providers/useAuth", () => ({
  useAuth: () => ({ user, accessToken: "token" }),
}));

vi.mock("@/api/chat", () => ({
  getChatContacts: vi.fn(),
  getChatMessages: vi.fn(async () => ({
    messages: [],
    has_more: false,
    can_send: true,
  })),
  markChatRead: vi.fn(),
}));

const contacts = ["Bob", "Carol"].map((username, index) => ({
  id: index + 2,
  username,
  created_at: "2026-01-01",
  profile_image_url: null,
}));

beforeEach(() => {
  vi.mocked(getChatContacts).mockReset().mockResolvedValue(contacts);
});

function openPicker() {
  fireEvent.click(screen.getByRole("button", { name: "Open chat" }));
}

function renderChat() {
  return render(
    <MemoryRouter initialEntries={["/collections"]}>
      <Routes>
        <Route
          element={
            <>
              <ChatUsersButton />
              <Outlet />
            </>
          }
        >
          <Route path="/collections" element={<div>Collections page</div>} />
          <Route path="/chat/:userId" element={<ChatPreviewPage />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

afterEach(cleanup);

test("lists contacts and filters them case-insensitively", async () => {
  renderChat();
  openPicker();
  expect(await screen.findByText("Bob")).toBeTruthy();
  const search = screen.getByRole("textbox", { name: "Search username" });

  fireEvent.change(search, { target: { value: " ARO " } });
  expect(screen.getByText("Carol")).toBeTruthy();
  expect(screen.queryByText("Bob")).toBeNull();

  fireEvent.change(search, { target: { value: "Zed" } });
  expect(screen.getByText("No users found")).toBeTruthy();
});

test("explains how to get contacts when there are none", async () => {
  vi.mocked(getChatContacts).mockResolvedValue([]);
  renderChat();
  openPicker();

  expect(await screen.findByText(/Share a collection/)).toBeTruthy();
});

test("retries after contacts fail to load", async () => {
  vi.mocked(getChatContacts).mockRejectedValueOnce(new Error("offline"));
  renderChat();
  openPicker();

  fireEvent.click(await screen.findByRole("button", { name: "Retry" }));

  expect(await screen.findByText("Bob")).toBeTruthy();
});

test("opens the selected contact's chat and returns", async () => {
  renderChat();
  openPicker();

  fireEvent.click(await screen.findByRole("button", { name: /Carol/ }));
  expect(await screen.findByRole("list", { name: "Messages" })).toBeTruthy();
  expect(screen.getByText("Carol")).toBeTruthy();
  expect(screen.queryByRole("dialog", { name: "Chats" })).toBeNull();

  fireEvent.click(screen.getByRole("button", { name: "Back" }));
  expect(screen.getByText("Collections page")).toBeTruthy();
});
