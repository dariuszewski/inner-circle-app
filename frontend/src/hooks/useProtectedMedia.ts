import { useEffect, useState } from "react";

import { fetchBlob } from "@/api/media";
import { useAuth } from "@/providers/useAuth";

const mediaCache = new Map<string, string>();

export function isProtectedMediaCached(url: string, userId: number) {
  return mediaCache.has(`${userId}:${url}`);
}

export function discardProtectedMedia(url: string) {
  for (const [cacheKey, cachedUrl] of mediaCache) {
    if (!cacheKey.endsWith(`:${url}`)) continue;

    URL.revokeObjectURL(cachedUrl);
    mediaCache.delete(cacheKey);
  }
}

export function useProtectedMediaState(
  url?: string | null,
  cache: boolean = true,
) {
  const { accessToken, user } = useAuth();

  const cacheKey = url && user ? `${user.id}:${url}` : null;

  const cachedUrl =
    cache && cacheKey && accessToken
      ? (mediaCache.get(cacheKey) ?? null)
      : null;

  const [mediaUrl, setMediaUrl] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [hasError, setHasError] = useState(false);

  useEffect(() => {
    if (!url || !accessToken || !cacheKey) return;

    if (cache && mediaCache.has(cacheKey)) return;

    const controller = new AbortController();
    let objectUrl: string | null = null;

    queueMicrotask(() => {
      if (controller.signal.aborted) return;

      setMediaUrl(null);
      setIsLoading(true);
      setHasError(false);
    });

    async function loadMedia() {
      if (!url || !accessToken || !cacheKey) return;

      try {
        const blob = await fetchBlob(url, accessToken, controller.signal);

        if (controller.signal.aborted) return;

        if (cache && mediaCache.has(cacheKey)) {
          objectUrl = mediaCache.get(cacheKey)!;
        } else {
          objectUrl = URL.createObjectURL(blob);

          if (cache) {
            mediaCache.set(cacheKey, objectUrl);
          }
        }

        setMediaUrl(objectUrl);
      } catch {
        if (!controller.signal.aborted) {
          setHasError(true);
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      }
    }

    void loadMedia();

    return () => {
      controller.abort();

      if (!cache && objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [url, accessToken, cacheKey, cache]);

  return {
    url: url && accessToken ? (cachedUrl ?? mediaUrl) : null,
    isLoading: Boolean(url && accessToken && !cachedUrl && isLoading),
    hasError: Boolean(url && (!accessToken || (!cachedUrl && hasError))),
  };
}

export function useProtectedMedia(url?: string | null) {
  return useProtectedMediaState(url).url;
}
