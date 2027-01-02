import type { UserResponsePublic } from "./userResponse";

export type ChatRecipient = Pick<
  UserResponsePublic,
  "id" | "username" | "profile_image_url"
>;

// The other side of a chat: a person or a collection.
export type ChatTarget = {
  kind: "users" | "collections";
  id: number;
};

export type ChatMessage = {
  id: number;
  chat_id: number;
  // Both are null for a member who has since left the group.
  sender_id: number | null;
  sender_username: string | null;
  sender_profile_image_url: string | null;
  content: string;
  created_at: string;
};

export type ChatHistory = {
  messages: ChatMessage[];
  has_more: boolean;
  can_send: boolean;
};

export type ChatUnread = {
  user_ids: number[];
  collection_ids: number[];
};

export type ChatEvent =
  // sent after every (re)connect, so anything missed can be reloaded
  | { type: "ready" }
  | {
      type: "message";
      kind: ChatTarget["kind"];
      target_id: number;
      message: ChatMessage;
    };

export function chatPath(user: ChatRecipient) {
  return `/chat/${user.id}`;
}

export function groupChatPath(collectionId: number) {
  return `/chat/collection/${collectionId}`;
}

export function chatPreviewState(user: ChatRecipient) {
  return {
    recipient: {
      id: user.id,
      username: user.username,
      profile_image_url: user.profile_image_url,
    },
  };
}

export function isChatRecipient(value: unknown): value is ChatRecipient {
  return (
    typeof value === "object" &&
    value !== null &&
    "id" in value &&
    typeof value.id === "number" &&
    "username" in value &&
    typeof value.username === "string" &&
    "profile_image_url" in value &&
    (typeof value.profile_image_url === "string" ||
      value.profile_image_url === null)
  );
}
