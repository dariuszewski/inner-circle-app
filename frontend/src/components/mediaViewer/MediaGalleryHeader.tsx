import CloseIcon from "@mui/icons-material/Close";
import Box from "@mui/material/Box";
import IconButton from "@mui/material/IconButton";
import Typography from "@mui/material/Typography";

import MediaGalleryActions from "./MediaGalleryActions";

type MediaGalleryHeaderProps = {
  currentIndex: number;
  total: number;
  canDelete: boolean;
  canSetCover: boolean;
  isCurrentCover: boolean;
  onDelete: () => void;
  onSetCover: () => void;
  onClose: () => void;
};

export default function MediaGalleryHeader({
  currentIndex,
  total,
  canDelete,
  canSetCover,
  isCurrentCover,
  onDelete,
  onSetCover,
  onClose,
}: MediaGalleryHeaderProps) {
  const iconButtonSx = {
    color: "common.white",
    backgroundColor: "transparent",
    "&:hover": { backgroundColor: "transparent" },
    "&:active": { backgroundColor: "transparent" },
  };

  return (
    <Box
      sx={{
        width: "100%",
        minHeight: { xs: 44, sm: 56 },
        px: { xs: 2, sm: 0 },
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
      }}
    >
      {canDelete || canSetCover ? (
        <MediaGalleryActions
          canDelete={canDelete}
          canSetCover={canSetCover}
          isCurrentCover={isCurrentCover}
          onDelete={onDelete}
          onSetCover={onSetCover}
        />
      ) : (
        <Box />
      )}
      <Typography
        variant="body2"
        aria-live="polite"
        sx={{
          position: "absolute",
          left: "50%",
          transform: "translateX(-50%)",
          color: "common.white",
        }}
      >
        {currentIndex + 1} / {total}
      </Typography>
      <IconButton
        aria-label="Close media gallery"
        disableRipple
        onClick={onClose}
        sx={iconButtonSx}
      >
        <CloseIcon />
      </IconButton>
    </Box>
  );
}
