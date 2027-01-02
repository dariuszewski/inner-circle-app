import { createContext, useContext } from "react";

import type { ChatEvent, ChatUnread } from "@/types/chat";

export type ChatContextValue = {
  unread: ChatUnread;
  refreshUnread: () => void;
  // Returns the function that unsubscribes.
  subscribe: (listener: (event: ChatEvent) => void) => () => void;
};

export const ChatContext = createContext<ChatContextValue>({
  unread: { user_ids: [], collection_ids: [] },
  refreshUnread: () => {},
  subscribe: () => () => {},
});

export function useChat() {
  return useContext(ChatContext);
}
