import { useEffect, useState } from "react";

import { getMediaDetails } from "../api/media";
import { useAuth } from "../providers/useAuth";
import type { MediaRetrieveDetailed } from "../types/collectionResponse";

type MediaDetailsState = {
  data: MediaRetrieveDetailed | null;
  isLoading: boolean;
  error: string | null;
};

export function useMediaDetails(
  mediaId?: number,
  reloadKey = 0,
): MediaDetailsState {
  const auth = useAuth();

  const [state, setState] = useState<{
    data: MediaRetrieveDetailed | null;
    isLoading: boolean;
    error: string | null;
  }>({
    data: null,
    isLoading: true,
    error: null,
  });

  useEffect(() => {
    let cancelled = false;
    const timer = setTimeout(() => {
      setState({
        data: null,
        isLoading: Boolean(auth.accessToken && mediaId),
        error: null,
      });

      if (!auth.accessToken || !mediaId) {
        return;
      }

      void getMediaDetails({
        mediaId,
        accessToken: auth.accessToken,
      })
        .then((data) => {
          if (!cancelled) {
            setState({
              data,
              isLoading: false,
              error: null,
            });
          }
        })
        .catch((error: unknown) => {
          if (!cancelled) {
            setState({
              data: null,
              isLoading: false,
              error:
                error instanceof Error
                  ? error.message
                  : "An unknown error occurred",
            });
          }
        });
    }, 0);

    return () => {
      clearTimeout(timer);
      cancelled = true;
    };
  }, [auth.accessToken, mediaId, reloadKey]);

  return state;
}
