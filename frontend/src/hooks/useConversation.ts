import { useCallback, useEffect, useState } from "react";

import { getChatMessages, markChatRead, sendChatMessage } from "@/api/chat";
import { useChat } from "@/providers/chat-context";
import { useAuth } from "@/providers/useAuth";
import type { ChatHistory, ChatMessage, ChatTarget } from "@/types/chat";

function merge(current: ChatMessage[], incoming: ChatMessage[]) {
  const byId = new Map(
    [...current, ...incoming].map((message) => [message.id, message]),
  );
  return [...byId.values()].sort((a, b) => a.id - b.id);
}

// Adds the newest page to what is already shown.
function addLatest(
  current: ChatHistory | null,
  latest: ChatHistory,
): ChatHistory {
  const newestShown = current?.messages.at(-1)?.id;
  // Too much was missed to join the two without a hole, so start over.
  const hasGap =
    latest.has_more &&
    newestShown !== undefined &&
    latest.messages[0].id > newestShown;
  if (!current?.messages.length || hasGap) return latest;

  return {
    messages: merge(current.messages, latest.messages),
    has_more: current.has_more,
    can_send: latest.can_send,
  };
}

export function useConversation({ kind, id }: ChatTarget) {
  const { accessToken } = useAuth();
  const { subscribe, refreshUnread } = useChat();
  const [history, setHistory] = useState<ChatHistory | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);

  const loadLatest = useCallback(
    (signal?: AbortSignal) => {
      if (!accessToken) return;
      getChatMessages(accessToken, { kind, id }, undefined, signal)
        .then((latest) => {
          setHistory((current) => addLatest(current, latest));
          setLoadFailed(false);
        })
        .catch(() => {
          if (!signal?.aborted) setLoadFailed(true);
        });
    },
    [accessToken, kind, id],
  );

  useEffect(() => {
    const controller = new AbortController();
    loadLatest(controller.signal);
    return () => controller.abort();
  }, [loadLatest]);

  useEffect(
    () =>
      subscribe((event) => {
        if (event.type === "ready") {
          loadLatest();
        } else if (event.kind === kind && event.target_id === id) {
          setHistory(
            (current) =>
              current && {
                ...current,
                messages: merge(current.messages, [event.message]),
              },
          );
        }
      }),
    [subscribe, loadLatest, kind, id],
  );

  const newestId = history?.messages.at(-1)?.id;

  useEffect(() => {
    if (!accessToken || newestId === undefined) return;

    // only counts as read once the app is actually on screen
    function markRead() {
      if (document.visibilityState !== "visible") return;
      markChatRead(accessToken!, { kind, id }, newestId!)
        .then(refreshUnread)
        .catch(() => {});
    }
    markRead();
    document.addEventListener("visibilitychange", markRead);
    return () => document.removeEventListener("visibilitychange", markRead);
  }, [accessToken, kind, id, newestId, refreshUnread]);

  async function loadOlder() {
    if (!accessToken || !history?.messages.length) return;
    const older = await getChatMessages(
      accessToken,
      { kind, id },
      history.messages[0].id,
    );
    setHistory(
      (current) =>
        current && {
          ...current,
          messages: merge(older.messages, current.messages),
          has_more: older.has_more,
        },
    );
  }

  async function send(content: string) {
    const message = await sendChatMessage(accessToken!, { kind, id }, content);
    setHistory(
      (current) =>
        current && {
          ...current,
          messages: merge(current.messages, [message]),
        },
    );
  }

  return { history, loadFailed, reload: () => loadLatest(), loadOlder, send };
}
