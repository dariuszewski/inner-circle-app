import type {
  ChatHistory,
  ChatMessage,
  ChatTarget,
  ChatUnread,
} from "@/types/chat";
import type { UserResponsePublic } from "@/types/userResponse";

import api from "./client";

export async function getChatContacts(
  accessToken: string,
  signal?: AbortSignal,
): Promise<UserResponsePublic[]> {
  return api.get<UserResponsePublic[]>("/api/chat/contacts", {
    token: accessToken,
    signal,
  });
}

function chatUrl({ kind, id }: ChatTarget) {
  return `/api/chat/${kind}/${id}`;
}

export async function getChatMessages(
  accessToken: string,
  target: ChatTarget,
  before?: number,
  signal?: AbortSignal,
): Promise<ChatHistory> {
  return api.get<ChatHistory>(`${chatUrl(target)}/messages`, {
    token: accessToken,
    params: { before },
    signal,
  });
}

export async function sendChatMessage(
  accessToken: string,
  target: ChatTarget,
  content: string,
): Promise<ChatMessage> {
  return api.post<ChatMessage>(`${chatUrl(target)}/messages`, {
    token: accessToken,
    body: { content },
  });
}

export async function markChatRead(
  accessToken: string,
  target: ChatTarget,
  messageId: number,
): Promise<void> {
  return api.post<void>(`${chatUrl(target)}/read`, {
    token: accessToken,
    body: { message_id: messageId },
  });
}

export async function getUnreadChats(
  accessToken: string,
  signal?: AbortSignal,
): Promise<ChatUnread> {
  return api.get<ChatUnread>("/api/chat/unread", {
    token: accessToken,
    signal,
  });
}
