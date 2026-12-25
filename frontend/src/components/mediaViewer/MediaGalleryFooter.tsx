import ChatBubbleIcon from "@mui/icons-material/ChatBubble";
import FavoriteIcon from "@mui/icons-material/Favorite";
import FavoriteBorderIcon from "@mui/icons-material/FavoriteBorder";
import Badge from "@mui/material/Badge";
import Box from "@mui/material/Box";
import IconButton from "@mui/material/IconButton";
import Menu from "@mui/material/Menu";
import MenuItem from "@mui/material/MenuItem";
import Typography from "@mui/material/Typography";
import { useState } from "react";

import type {
  MediaRetrieve,
  MediaRetrieveDetailed,
  ReactionType,
} from "../../types/collectionResponse";
import UploaderDetails from "./UploaderDetails";

type MediaGalleryFooterProps = {
  media: MediaRetrieve;
  details: MediaRetrieveDetailed | null;
  currentUserId?: number;
  detailsLoading: boolean;
  detailsError: string | null;
  actionLoading: boolean;
  actionError: string | null;
  commentsOpen: boolean;
  onReaction: (type: ReactionType) => Promise<void>;
  onOpenComments: () => void;
};

const reactionOptions: {
  type: ReactionType;
  label: string;
  emoji: string;
}[] = [
  { type: "like", label: "Like", emoji: "👍" },
  { type: "love", label: "Love", emoji: "❤️" },
  { type: "haha", label: "Haha", emoji: "😂" },
  { type: "wow", label: "Wow", emoji: "😮" },
  { type: "sad", label: "Sad", emoji: "😢" },
  { type: "angry", label: "Angry", emoji: "😡" },
];

export default function MediaGalleryFooter({
  media,
  details,
  currentUserId,
  detailsLoading,
  detailsError,
  actionLoading,
  actionError,
  commentsOpen,
  onReaction,
  onOpenComments,
}: MediaGalleryFooterProps) {
  const [reactionMenuAnchor, setReactionMenuAnchor] =
    useState<HTMLElement | null>(null);
  const currentReaction = details?.reactions.find(
    (reaction) => reaction.user.id === currentUserId,
  );

  return (
    <>
      <Box
        sx={{
          flexShrink: 0,
          minHeight: { xs: 56, sm: 80 },
          width: "100%",
          px: { xs: 2, sm: 0 },
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 1,
          color: "common.white",
        }}
      >
        <Box sx={{ minWidth: 0, flex: 1 }}>
          <UploaderDetails key={media.id} media={media} />
        </Box>
        <Box sx={{ display: "flex", alignItems: "center", flexShrink: 0 }}>
          <IconButton
            aria-label="Choose a reaction"
            disabled={!details || detailsLoading || actionLoading}
            onClick={(event) => setReactionMenuAnchor(event.currentTarget)}
            sx={{
              color: currentReaction ? "error.light" : "common.white",
              backgroundColor: "grey.900",
              "&:hover": { backgroundColor: "grey.800" },
              "&:active": { backgroundColor: "grey.800" },
              "&.Mui-disabled": {
                backgroundColor: "grey.900",
                color: "grey.600",
              },
            }}
          >
            <Badge badgeContent={details?.reactions.length ?? 0} color="error">
              {currentReaction ? <FavoriteIcon /> : <FavoriteBorderIcon />}
            </Badge>
          </IconButton>
          <IconButton
            aria-label="Open comments"
            disabled={!details && !detailsError}
            onClick={onOpenComments}
            sx={{
              color: "common.white",
              backgroundColor: "grey.900",
              "&:hover": { backgroundColor: "grey.800" },
              "&:active": { backgroundColor: "grey.800" },
              "&.Mui-disabled": {
                backgroundColor: "grey.900",
                color: "grey.600",
              },
            }}
          >
            <Badge badgeContent={details?.comments.length ?? 0} color="primary">
              <ChatBubbleIcon />
            </Badge>
          </IconButton>
        </Box>
      </Box>
      <Menu
        anchorEl={reactionMenuAnchor}
        open={Boolean(reactionMenuAnchor)}
        onClose={() => setReactionMenuAnchor(null)}
        slotProps={{
          paper: {
            sx: {
              backgroundColor: "grey.900",
              backgroundImage: "none",
              width: 320,
              maxWidth: "calc(100vw - 24px)",
              maxHeight: "min(60dvh, 420px)",
              color: "common.white",
              "& .MuiMenuItem-root:hover": {
                backgroundColor: "grey.800",
              },
              "& .MuiMenuItem-root.Mui-selected": {
                backgroundColor: "grey.800",
              },
              "& .MuiMenuItem-root.Mui-selected:hover": {
                backgroundColor: "grey.700",
              },
            },
          },
        }}
      >
        {reactionOptions.map((option) => {
          const count =
            details?.reactions.filter(
              (reaction) => reaction.type === option.type,
            ).length ?? 0;

          return (
            <MenuItem
              key={option.type}
              selected={currentReaction?.type === option.type}
              disabled={actionLoading}
              onClick={() => {
                setReactionMenuAnchor(null);
                void onReaction(option.type);
              }}
              sx={{ py: 0.75 }}
            >
              <Box sx={{ minWidth: 0, width: "100%" }}>
                <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
                  <Box component="span" aria-hidden="true">
                    {option.emoji}
                  </Box>
                  <Typography component="span" sx={{ flex: 1 }}>
                    {option.label}
                  </Typography>
                  <Typography
                    component="span"
                    variant="body2"
                    sx={{ fontWeight: 700 }}
                  >
                    {count}
                  </Typography>
                </Box>
              </Box>
            </MenuItem>
          );
        })}
      </Menu>
      {actionError && !commentsOpen && (
        <Typography role="alert" variant="caption" color="error.light">
          {actionError}
        </Typography>
      )}
    </>
  );
}
