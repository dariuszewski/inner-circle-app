import BrokenImageIcon from "@mui/icons-material/BrokenImage";
import ImageIcon from "@mui/icons-material/Image";
import PictureAsPdfIcon from "@mui/icons-material/PictureAsPdf";
import VideoFileIcon from "@mui/icons-material/VideoFile";
import Box from "@mui/material/Box";
import Checkbox from "@mui/material/Checkbox";
import Skeleton from "@mui/material/Skeleton";
import { useEffect, useRef, useState } from "react";

import {
  discardProtectedMedia,
  useProtectedMediaState,
} from "@/hooks/useProtectedMedia";

type CollectionItemProps = {
  src: string | null;
  fallbackSrc?: string;
  alt?: string;
  mediaType?: string;
  onClick?: () => void;
  selectionMode?: boolean;
  selected?: boolean;
  onEnterSelectionMode?: () => void;
  onToggleSelected?: () => void;
};

function MediaTypeBadge({
  isVideo,
  isPdf,
}: {
  isVideo: boolean;
  isPdf: boolean;
}) {
  return (
    <Box
      aria-label={isVideo ? "Video media" : isPdf ? "PDF media" : "Image media"}
      sx={{
        position: "absolute",
        right: 8,
        bottom: 8,
        zIndex: 1,
        width: 28,
        height: 28,
        borderRadius: "50%",
        display: "grid",
        placeItems: "center",
        color: "common.white",
        bgcolor: "rgba(15, 23, 42, 0.78)",
        pointerEvents: "none",
      }}
    >
      {isVideo ? (
        <VideoFileIcon sx={{ fontSize: 16 }} />
      ) : isPdf ? (
        <PictureAsPdfIcon sx={{ fontSize: 16 }} />
      ) : (
        <ImageIcon sx={{ fontSize: 16 }} />
      )}
    </Box>
  );
}

export default function CollectionItem({
  src,
  fallbackSrc,
  alt = "",
  mediaType = "image",
  onClick,
  selectionMode = false,
  selected = false,
  onEnterSelectionMode,
  onToggleSelected,
}: CollectionItemProps) {
  const longPressTimer = useRef<number | null>(null);
  const suppressClick = useRef(false);
  const pointerStart = useRef<{ x: number; y: number } | null>(null);
  const isVideo = mediaType === "video";
  const isPdf = mediaType === "pdf";
  const isImage = !isVideo && !isPdf;
  const supportsThumbnail = isImage || isPdf || isVideo;
  const [previewError, setPreviewError] = useState(false);
  const { url: imageUrl, hasError } = useProtectedMediaState(
    supportsThumbnail ? src : undefined,
  );
  const shouldUseFallback = isImage && (!src || hasError);
  const { url: fallbackUrl, hasError: fallbackHasError } =
    useProtectedMediaState(shouldUseFallback ? fallbackSrc : undefined);
  const resolvedImageUrl = imageUrl ?? fallbackUrl;
  const failed = shouldUseFallback && (!fallbackSrc || fallbackHasError);
  const shouldShowPdfIcon = isPdf && (!src || hasError || previewError);
  const shouldShowVideoIcon = isVideo && (!src || hasError || previewError);
  const actionLabel = selectionMode
    ? `${selected ? "Deselect" : "Select"} ${alt || (isVideo ? "video" : isPdf ? "PDF" : "image")}`
    : `Open ${alt || (isVideo ? "video" : isPdf ? "PDF" : "image")}`;

  useEffect(() => {
    return () => {
      if (longPressTimer.current !== null) {
        window.clearTimeout(longPressTimer.current);
      }
    };
  }, []);

  const clearLongPress = () => {
    if (longPressTimer.current !== null) {
      window.clearTimeout(longPressTimer.current);
      longPressTimer.current = null;
    }
  };

  const enterSelectionMode = () => {
    suppressClick.current = true;
    onEnterSelectionMode?.();
    onToggleSelected?.();
  };

  const handlePointerDown = (event: React.PointerEvent<HTMLButtonElement>) => {
    if (selectionMode || event.button !== 0) return;

    pointerStart.current = { x: event.clientX, y: event.clientY };
    clearLongPress();
    longPressTimer.current = window.setTimeout(() => {
      longPressTimer.current = null;
      enterSelectionMode();
    }, 500);
  };

  // Cancel long-press when the pointer moves so scrolling or swiping does not enter selection mode.
  const handlePointerMove = (event: React.PointerEvent<HTMLButtonElement>) => {
    if (!pointerStart.current) return;

    const distance = Math.hypot(
      event.clientX - pointerStart.current.x,
      event.clientY - pointerStart.current.y,
    );
    if (distance > 10) {
      clearLongPress();
      pointerStart.current = null;
    }
  };

  const handlePointerUp = () => {
    clearLongPress();
    pointerStart.current = null;
  };

  if (isImage && failed) {
    return (
      <Box
        role="img"
        aria-label="Failed to load media"
        sx={{
          aspectRatio: "3 / 4",
          borderRadius: 2,
          display: "grid",
          placeItems: "center",
          color: "text.secondary",
          bgcolor: "action.hover",
        }}
      >
        <BrokenImageIcon fontSize="large" />
      </Box>
    );
  }

  if (
    supportsThumbnail &&
    !resolvedImageUrl &&
    !shouldShowPdfIcon &&
    !shouldShowVideoIcon
  ) {
    return (
      <Box
        sx={{
          aspectRatio: "3 / 4",
          position: "relative",
          borderRadius: 2,
        }}
      >
        <Skeleton
          variant="rounded"
          aria-label="Loading media"
          sx={{
            width: "100%",
            height: "100%",
            borderRadius: 2,
          }}
        />
      </Box>
    );
  }

  return (
    <Box
      sx={{
        position: "relative",
        aspectRatio: "3 / 4",
        borderRadius: 2,
        overflow: "hidden",
        bgcolor: "background.paper",
        boxShadow: (theme) =>
          theme.palette.mode === "dark"
            ? "0 12px 28px rgba(0,0,0,0.35)"
            : "0 12px 28px rgba(15,23,42,0.08)",
        "&:hover .collection-item-image": {
          transform: "scale(1.04)",
        },
      }}
    >
      <Box
        component="button"
        type="button"
        aria-label={actionLabel}
        aria-pressed={selectionMode ? selected : undefined}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerUp}
        onContextMenu={(event) => {
          event.preventDefault();
          if (!selectionMode) enterSelectionMode();
        }}
        onDragStart={(event) => event.preventDefault()}
        onClick={() => {
          if (suppressClick.current) {
            suppressClick.current = false;
            return;
          }
          if (selectionMode) {
            onToggleSelected?.();
          } else {
            onClick?.();
          }
        }}
        sx={{
          position: "absolute",
          inset: 0,
          width: "100%",
          height: "100%",
          p: 0,
          border: 0,
          color: "inherit",
          textAlign: "inherit",
          bgcolor: "transparent",
          cursor: "pointer",
          touchAction: "pan-y",
          WebkitTouchCallout: "none",
          userSelect: "none",
          "&:focus-visible": {
            outline: "2px solid",
            outlineColor: "primary.main",
            outlineOffset: -2,
          },
        }}
      >
        {selectionMode && (
          <Checkbox
            checked={selected}
            disableRipple
            tabIndex={-1}
            aria-hidden="true"
            sx={{
              position: "absolute",
              left: 6,
              top: 6,
              zIndex: 2,
              width: 28,
              height: 28,
              p: 0,
              borderRadius: "50%",
              color: "common.white",
              bgcolor: "rgba(15, 23, 42, 0.72)",
              "&.Mui-checked": {
                color: "primary.main",
                bgcolor: "common.white",
              },
              "& .MuiSvgIcon-root": {
                fontSize: 16,
              },
            }}
          />
        )}
        {!shouldShowPdfIcon && !shouldShowVideoIcon && (
          <MediaTypeBadge isVideo={isVideo} isPdf={isPdf} />
        )}
        {shouldShowVideoIcon ? (
          <Box
            sx={{
              width: "100%",
              height: "100%",
              display: "grid",
              placeItems: "center",
              color: "common.white",
              bgcolor: "grey.900",
            }}
          >
            <VideoFileIcon sx={{ fontSize: 56 }} />
          </Box>
        ) : shouldShowPdfIcon ? (
          <Box
            sx={{
              width: "100%",
              height: "100%",
              display: "grid",
              placeItems: "center",
              color: "common.white",
              bgcolor: "grey.900",
            }}
          >
            <PictureAsPdfIcon sx={{ fontSize: 56 }} />
          </Box>
        ) : supportsThumbnail ? (
          <Box
            className="collection-item-image"
            component="img"
            src={resolvedImageUrl ?? undefined}
            alt={alt}
            onError={() => {
              setPreviewError(true);
              if ((isPdf || isVideo) && src) {
                discardProtectedMedia(src);
              }
            }}
            sx={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              display: "block",
              transition: "transform 0.35s ease",
            }}
          />
        ) : (
          <PictureAsPdfIcon sx={{ fontSize: 56 }} />
        )}
      </Box>
    </Box>
  );
}
