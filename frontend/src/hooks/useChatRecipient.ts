import { useEffect, useState } from "react";
import { useLocation, useParams } from "react-router";

import { getUser } from "@/api/user";
import { useAuth } from "@/providers/useAuth";
import { type ChatRecipient, isChatRecipient } from "@/types/chat";

type LoadedRecipient = {
  id: number;
  recipient: ChatRecipient | null;
};

export function useChatRecipient() {
  const { user, accessToken } = useAuth();
  const id = Number(useParams().userId);
  const state: unknown = useLocation().state;
  const [loaded, setLoaded] = useState<LoadedRecipient | null>(null);

  const fromState =
    typeof state === "object" &&
    state !== null &&
    "recipient" in state &&
    isChatRecipient(state.recipient) &&
    state.recipient.id === id
      ? state.recipient
      : null;
  const known = fromState ?? (user?.id === id ? user : null);
  const needsFetch = !known && Number.isInteger(id) && id > 0;

  // Direct links and bookmarks carry no state, so ask the server.
  useEffect(() => {
    if (!needsFetch || !accessToken) return;

    const controller = new AbortController();
    getUser(accessToken, id, controller.signal)
      .then((recipient) => setLoaded({ id, recipient }))
      .catch(() => {
        if (!controller.signal.aborted) setLoaded({ id, recipient: null });
      });

    return () => controller.abort();
  }, [needsFetch, accessToken, id]);

  return {
    recipient: known ?? (loaded?.id === id ? loaded.recipient : null),
    isLoading: needsFetch && loaded?.id !== id,
  };
}
