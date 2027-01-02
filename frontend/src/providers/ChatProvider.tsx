import {
  type ReactNode,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";

import { getUnreadChats } from "@/api/chat";
import type { ChatEvent, ChatUnread } from "@/types/chat";

import { ChatContext } from "./chat-context";
import { useAuth } from "./useAuth";

const MAX_RETRY_MS = 30_000;
const POLICY_VIOLATION = 1008;

function socketUrl() {
  const url = new URL("/api/chat/ws", window.location.origin);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  return url.toString();
}

export function ChatProvider({ children }: { children: ReactNode }) {
  const { accessToken } = useAuth();
  const [unread, setUnread] = useState<ChatUnread>({
    user_ids: [],
    collection_ids: [],
  });
  const listeners = useRef(new Set<(event: ChatEvent) => void>());

  const refreshUnread = useCallback(() => {
    if (!accessToken) return;
    getUnreadChats(accessToken)
      .then(setUnread)
      // the dots are a hint, the next message or reconnect tries again
      .catch(() => {});
  }, [accessToken]);

  const subscribe = useCallback((listener: (event: ChatEvent) => void) => {
    listeners.current.add(listener);
    return () => {
      listeners.current.delete(listener);
    };
  }, []);

  useEffect(refreshUnread, [refreshUnread]);

  useEffect(() => {
    if (!accessToken) return;

    let socket: WebSocket;
    let timer: number | undefined;
    let attempt = 0;
    let stopped = false;

    function connect() {
      socket = new WebSocket(socketUrl());
      socket.onopen = () => socket.send(accessToken!);
      socket.onmessage = ({ data }) => {
        const event = JSON.parse(data) as ChatEvent;
        if (event.type === "ready") attempt = 0;
        listeners.current.forEach((listener) => listener(event));
        refreshUnread();
      };
      socket.onclose = ({ code }) => {
        // a refused token won't get better by retrying
        if (stopped || code === POLICY_VIOLATION) return;
        timer = window.setTimeout(
          connect,
          Math.min(1000 * 2 ** attempt++, MAX_RETRY_MS),
        );
      };
    }
    connect();

    return () => {
      stopped = true;
      window.clearTimeout(timer);
      socket.close();
    };
  }, [accessToken, refreshUnread]);

  return (
    <ChatContext.Provider value={{ unread, refreshUnread, subscribe }}>
      {children}
    </ChatContext.Provider>
  );
}
