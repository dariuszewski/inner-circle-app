import NavigateBeforeIcon from "@mui/icons-material/NavigateBefore";
import NavigateNextIcon from "@mui/icons-material/NavigateNext";
import Box from "@mui/material/Box";
import IconButton from "@mui/material/IconButton";
import { type TouchEvent, useRef } from "react";

import type { MediaRetrieve } from "../../types/collectionResponse";
import GalleryMedia from "./GalleryMedia";

type MediaGalleryNavigationProps = {
  media: MediaRetrieve[];
  activeIndex: number;
  onNavigate: (index: number) => void;
};

export default function MediaGalleryNavigation({
  media,
  activeIndex,
  onNavigate,
}: MediaGalleryNavigationProps) {
  const touchStart = useRef<{ x: number; y: number } | null>(null);
  const selectedMedia = media[activeIndex];

  function handleTouchEnd(event: TouchEvent<HTMLDivElement>) {
    const start = touchStart.current;
    touchStart.current = null;
    if (!start) return;

    const touch = event.changedTouches[0];
    const deltaX = touch.clientX - start.x;
    const deltaY = touch.clientY - start.y;
    if (Math.abs(deltaX) < 48 || Math.abs(deltaX) < Math.abs(deltaY) * 1.2) {
      return;
    }

    if (deltaX < 0 && activeIndex < media.length - 1) {
      onNavigate(activeIndex + 1);
    } else if (deltaX > 0 && activeIndex > 0) {
      onNavigate(activeIndex - 1);
    }
  }

  const navigationButtonSx = {
    position: "absolute",
    top: "50%",
    transform: "translateY(-50%)",
    width: 48,
    height: 48,
    color: "common.white",
    backgroundColor: "transparent",
    "&:hover": { backgroundColor: "transparent" },
    "&:active": { backgroundColor: "transparent" },
    "&.Mui-disabled": { color: "rgba(255,255,255,0.3)" },
  };

  return (
    <Box
      sx={{
        position: "relative",
        flex: 1,
        minHeight: 0,
        width: "100%",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <Box
        key={selectedMedia.id}
        sx={{
          width: "100%",
          height: "100%",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          touchAction: "pan-y",
        }}
        onTouchStart={(event) => {
          const touch = event.touches[0];
          touchStart.current = { x: touch.clientX, y: touch.clientY };
        }}
        onTouchEnd={handleTouchEnd}
        onTouchCancel={() => {
          touchStart.current = null;
        }}
      >
        <GalleryMedia media={selectedMedia} />
      </Box>
      {media.length > 1 && (
        <>
          <IconButton
            aria-label="Previous media"
            disableRipple
            disabled={activeIndex === 0}
            onClick={() => onNavigate(activeIndex - 1)}
            sx={{ ...navigationButtonSx, left: { xs: 0, sm: 2 } }}
          >
            <NavigateBeforeIcon />
          </IconButton>
          <IconButton
            aria-label="Next media"
            disableRipple
            disabled={activeIndex === media.length - 1}
            onClick={() => onNavigate(activeIndex + 1)}
            sx={{ ...navigationButtonSx, right: { xs: 0, sm: 2 } }}
          >
            <NavigateNextIcon />
          </IconButton>
        </>
      )}
    </Box>
  );
}
