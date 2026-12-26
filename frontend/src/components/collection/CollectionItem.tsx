import BrokenImageIcon from "@mui/icons-material/BrokenImage";
import PictureAsPdfIcon from "@mui/icons-material/PictureAsPdf";
import VideoFileIcon from "@mui/icons-material/VideoFile";
import Box from "@mui/material/Box";
import Skeleton from "@mui/material/Skeleton";
import { useState } from "react";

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
};

export default function CollectionItem({
  src,
  fallbackSrc,
  alt = "",
  mediaType = "image",
  onClick,
}: CollectionItemProps) {
  const isVideo = mediaType === "video";
  const isPdf = mediaType === "pdf";
  const isImage = !isVideo && !isPdf;
  const supportsThumbnail = isImage || isPdf;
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

  if (supportsThumbnail && !resolvedImageUrl && !shouldShowPdfIcon) {
    return (
      <Skeleton
        variant="rounded"
        aria-label="Loading media"
        sx={{
          aspectRatio: "3 / 4",
          width: "100%",
          height: "auto",
          borderRadius: 2,
        }}
      />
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
        aria-label={`Open ${alt || (isVideo ? "video" : isPdf ? "PDF" : "image")}`}
        onClick={onClick}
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
          "&:focus-visible": {
            outline: "2px solid",
            outlineColor: "primary.main",
            outlineOffset: -2,
          },
        }}
      >
        {isVideo ? (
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
              if (isPdf && src) {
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
