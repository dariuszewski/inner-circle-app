import DeleteOutlinedIcon from "@mui/icons-material/DeleteOutlined";
import Avatar from "@mui/material/Avatar";
import Box from "@mui/material/Box";
import IconButton from "@mui/material/IconButton";
import Typography from "@mui/material/Typography";

import { useProtectedMedia } from "../../hooks/useProtectedMedia";
import type { CommentRetrieve } from "../../types/collectionResponse";

type MediaCommentItemProps = {
  comment: CommentRetrieve;
  canDelete: boolean;
  deleteDisabled: boolean;
  onDelete: (commentId: number) => void;
};

export default function MediaCommentItem({
  comment,
  canDelete,
  deleteDisabled,
  onDelete,
}: MediaCommentItemProps) {
  const profileImageUrl = useProtectedMedia(comment.author?.profile_image_url);
  const createdAt = new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(comment.created_at));

  return (
    <Box sx={{ display: "flex", alignItems: "flex-start", gap: 1 }}>
      <Avatar
        src={profileImageUrl ?? undefined}
        alt={comment.author?.username ?? "Former member"}
        sx={{ width: 32, height: 32, flexShrink: 0 }}
      >
        {comment.author?.username.slice(0, 1).toUpperCase() ?? "?"}
      </Avatar>
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <Box
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 0.75,
            width: "100%",
            minWidth: 0,
          }}
        >
          <Typography
            variant="caption"
            sx={{ fontWeight: 700, color: "common.white", minWidth: 0 }}
            noWrap
          >
            {comment.author?.username ?? "Former member"}
          </Typography>
          <Typography variant="caption" color="grey.500" aria-hidden="true">
            ·
          </Typography>
          <Typography variant="caption" color="grey.400" noWrap>
            {createdAt}
          </Typography>
          {canDelete && (
            <IconButton
              aria-label="Delete your comment"
              disabled={deleteDisabled}
              onClick={() => onDelete(comment.id)}
              size="small"
              sx={{
                ml: "auto",
                width: 28,
                height: 28,
                flexShrink: 0,
                color: "error.light",
                "&:hover": { color: "error.main", backgroundColor: "grey.800" },
              }}
            >
              <DeleteOutlinedIcon fontSize="small" />
            </IconButton>
          )}
        </Box>
        <Typography
          variant="body2"
          color="grey.200"
          sx={{
            mt: 0.5,
            p: 1,
            borderRadius: 1,
            backgroundColor: "grey.800",
            whiteSpace: "pre-wrap",
            overflowWrap: "anywhere",
          }}
        >
          {comment.content}
        </Typography>
      </Box>
    </Box>
  );
}
