// @vitest-environment jsdom

import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { getChatMessages, markChatRead, sendChatMessage } from "@/api/chat";
import { ApiError } from "@/api/client";
import ChatConversation from "@/components/chat/ChatConversation";
import { ChatContext } from "@/providers/chat-context";
import type { ChatEvent, ChatMessage } from "@/types/chat";

vi.mock("@/providers/useAuth", () => ({
  useAuth: () => ({ user: { id: 1 }, accessToken: "token" }),
}));

vi.mock("@/api/chat", () => ({
  getChatMessages: vi.fn(),
  sendChatMessage: vi.fn(),
  markChatRead: vi.fn(),
}));

vi.mock("@/hooks/useProtectedMedia", () => ({
  useProtectedMedia: () => null,
}));

const target = { kind: "users", id: 2 } as const;

function message(id: number, content: string, senderId: number | null = 2) {
  return {
    id,
    chat_id: 1,
    sender_id: senderId,
    sender_username: senderId === null ? null : "Bob",
    sender_profile_image_url: null,
    content,
    created_at: `2026-01-0${id}T12:00:00Z`,
  } satisfies ChatMessage;
}

function history(messages: ChatMessage[], canSend = true) {
  return { messages, has_more: false, can_send: canSend };
}

beforeEach(() => {
  vi.mocked(getChatMessages).mockReset().mockResolvedValue(history([]));
  vi.mocked(sendChatMessage).mockReset();
  vi.mocked(markChatRead).mockReset().mockResolvedValue();
});

afterEach(cleanup);

async function typeAndSend(text: string) {
  const input = await screen.findByRole<HTMLInputElement>("textbox", {
    name: "Message",
  });
  fireEvent.change(input, { target: { value: text } });
  fireEvent.click(screen.getByRole("button", { name: "Send message" }));
  return input;
}

test("shows the history and marks its newest message as read", async () => {
  vi.mocked(getChatMessages).mockResolvedValue(
    history([message(1, "Hi", 1), message(2, "Bye", null)]),
  );
  render(<ChatConversation target={target} />);

  expect(await screen.findByText("Bye")).toBeTruthy();
  expect(screen.getByText(/^You -/)).toBeTruthy();
  expect(screen.getByText(/^Former member -/)).toBeTruthy();
  expect(markChatRead).toHaveBeenCalledWith("token", target, 2);
});

test("adds pushed messages for this chat only, without duplicates", async () => {
  let push: (event: ChatEvent) => void = () => {};
  render(
    <ChatContext.Provider
      value={{
        unread: { user_ids: [], collection_ids: [] },
        refreshUnread: () => {},
        subscribe: (listener) => {
          push = listener;
          return () => {};
        },
      }}
    >
      <ChatConversation target={target} />
    </ChatContext.Provider>,
  );
  await screen.findByText("No messages yet. Say hi!");
  const event = {
    type: "message",
    kind: "users",
    target_id: 2,
    message: message(1, "Pushed"),
  } as const;

  act(() => {
    push(event);
    push(event);
    push({ ...event, target_id: 3, message: message(2, "Elsewhere") });
  });

  expect(screen.getAllByText("Pushed")).toHaveLength(1);
  expect(screen.queryByText("Elsewhere")).toBeNull();
});

test("keeps the text after a failed send and can retry", async () => {
  vi.mocked(sendChatMessage)
    .mockRejectedValueOnce(new Error("offline"))
    .mockResolvedValue(message(1, "Hello", 1));
  render(<ChatConversation target={target} />);

  const input = await typeAndSend("  Hello  ");
  expect(await screen.findByText("Message not sent.")).toBeTruthy();
  expect(input.value).toBe("  Hello  ");

  fireEvent.click(screen.getByRole("button", { name: "Retry" }));

  expect(await screen.findByText("Hello")).toBeTruthy();
  expect(sendChatMessage).toHaveBeenLastCalledWith("token", target, "Hello");
  expect(screen.queryByText("Message not sent.")).toBeNull();
  expect(input.value).toBe("");
});

test("does not offer a retry when sending is refused", async () => {
  vi.mocked(sendChatMessage).mockRejectedValue(
    new ApiError(403, "Not allowed."),
  );
  render(<ChatConversation target={target} />);

  await typeAndSend("Hello");

  expect(await screen.findByText("Not allowed.")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Retry" })).toBeNull();
});

test("hides the message box in a read-only chat", async () => {
  vi.mocked(getChatMessages).mockResolvedValue(history([], false));
  render(<ChatConversation target={target} />);

  expect(await screen.findByText(/read-only/)).toBeTruthy();
  expect(screen.queryByRole("textbox")).toBeNull();
});
