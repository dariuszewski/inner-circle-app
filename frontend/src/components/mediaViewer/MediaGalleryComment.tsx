import CloseIcon from "@mui/icons-material/Close";
import PictureAsPdfIcon from "@mui/icons-material/PictureAsPdf";
import SendIcon from "@mui/icons-material/Send";
import VideoFileIcon from "@mui/icons-material/VideoFile";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import CircularProgress from "@mui/material/CircularProgress";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";
import Divider from "@mui/material/Divider";
import IconButton from "@mui/material/IconButton";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { type SubmitEventHandler, useState } from "react";

import { useProtectedMedia } from "../../hooks/useProtectedMedia";
import type {
  MediaRetrieve,
  MediaRetrieveDetailed,
} from "../../types/collectionResponse";
import MediaCommentItem from "./MediaComment";

type MediaGalleryCommentProps = {
  open: boolean;
  media: MediaRetrieve;
  details: MediaRetrieveDetailed | null;
  detailsLoading: boolean;
  detailsError: string | null;
  actionLoading: boolean;
  actionError: string | null;
  currentUserId?: number;
  canComment: boolean;
  onClose: () => void;
  onClearError: () => void;
  onSubmit: (content: string) => Promise<boolean>;
  onDelete: (commentId: number) => Promise<boolean>;
};

export default function MediaGalleryComment({
  open,
  media,
  details,
  detailsLoading,
  detailsError,
  actionLoading,
  actionError,
  currentUserId,
  canComment,
  onClose,
  onClearError,
  onSubmit,
  onDelete,
}: MediaGalleryCommentProps) {
  const [commentText, setCommentText] = useState("");
  const [commentToDelete, setCommentToDelete] = useState<number | null>(null);
  const previewUrl = useProtectedMedia(
    media.media_type === "image" ? media.media_url : undefined,
  );

  const handleSubmit: SubmitEventHandler<HTMLFormElement> = async (event) => {
    event.preventDefault();
    const content = commentText.trim();
    if (!content || actionLoading || !canComment) return;

    if (await onSubmit(content)) {
      setCommentText("");
    }
  };

  return (
    <>
      <Dialog
        open={open}
        onClose={onClose}
        fullWidth
        maxWidth="sm"
        sx={{
          zIndex: (theme) => theme.zIndex.modal + 1,
          "& .MuiDialog-container": { alignItems: "flex-end" },
          "& .MuiDialog-paper": {
            position: "absolute",
            bottom: 0,
            m: 0,
            width: "100%",
            maxWidth: 600,
            height: "min(70dvh, 560px)",
            maxHeight: "80dvh",
            borderRadius: "16px 16px 0 0",
            overflow: "hidden",
            backgroundColor: "grey.900",
            backgroundImage: "none",
            color: "common.white",
          },
        }}
      >
        <Box
          sx={{
            height: "100%",
            display: "flex",
            flexDirection: "column",
            pt: 1,
            pb: "max(env(safe-area-inset-bottom, 0px), 12px)",
          }}
        >
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              px: 2,
              pb: 1,
            }}
          >
            <Typography variant="h6" color="common.white">
              Comments
            </Typography>
            <IconButton
              aria-label="Close comments"
              onClick={onClose}
              sx={{
                color: "grey.300",
                "&:hover": { backgroundColor: "grey.800" },
              }}
            >
              <CloseIcon />
            </IconButton>
          </Box>
          <Divider sx={{ borderColor: "rgba(255,255,255,0.14)" }} />
          <Box
            sx={{
              flex: 1,
              minHeight: 0,
              overflowY: "auto",
              px: 2,
              py: 1.5,
            }}
          >
            {detailsLoading ? (
              <Box sx={{ display: "flex", justifyContent: "center", py: 3 }}>
                <CircularProgress size={24} />
              </Box>
            ) : detailsError ? (
              <Typography color="error" role="alert">
                {detailsError}
              </Typography>
            ) : details?.comments.length ? (
              <Box sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
                {details.comments.map((comment) => (
                  <MediaCommentItem
                    key={comment.id}
                    comment={comment}
                    canDelete={comment.author?.id === currentUserId}
                    deleteDisabled={actionLoading}
                    onDelete={(commentId) => {
                      onClearError();
                      setCommentToDelete(commentId);
                    }}
                  />
                ))}
              </Box>
            ) : (
              <Typography variant="body2" color="grey.400">
                No comments yet.
              </Typography>
            )}
          </Box>
          {actionError && (
            <Typography
              role="alert"
              color="error"
              variant="caption"
              sx={{ px: 2 }}
            >
              {actionError}
            </Typography>
          )}
          <Box
            component="form"
            onSubmit={handleSubmit}
            sx={{
              width: "100%",
              boxSizing: "border-box",
              display: "flex",
              alignItems: "center",
              gap: 1,
              pl: 2,
              pr: 1,
              pt: 1,
            }}
          >
            {media.media_type === "image" && previewUrl ? (
              <Box
                component="img"
                src={previewUrl}
                alt="Photo being commented on"
                sx={{
                  width: 40,
                  height: 40,
                  flexShrink: 0,
                  objectFit: "cover",
                  borderRadius: 1,
                }}
              />
            ) : media.media_type === "video" ? (
              <Box
                aria-label="Video being commented on"
                sx={{
                  width: 40,
                  height: 40,
                  flexShrink: 0,
                  display: "grid",
                  placeItems: "center",
                  color: "grey.300",
                  backgroundColor: "grey.800",
                  borderRadius: 1,
                }}
              >
                <VideoFileIcon fontSize="small" />
              </Box>
            ) : (
              <Box
                aria-label="PDF being commented on"
                sx={{
                  width: 40,
                  height: 40,
                  flexShrink: 0,
                  display: "grid",
                  placeItems: "center",
                  color: "error.light",
                  backgroundColor: "grey.800",
                  borderRadius: 1,
                }}
              >
                <PictureAsPdfIcon fontSize="small" />
              </Box>
            )}
            <TextField
              value={commentText}
              onChange={(event) => setCommentText(event.target.value)}
              placeholder="Write a comment"
              aria-label="Write a comment"
              size="small"
              multiline
              maxRows={2}
              disabled={actionLoading || !canComment}
              slotProps={{ htmlInput: { maxLength: 1000 } }}
              sx={{
                minWidth: 0,
                width: 0,
                flex: "1 1 0%",
                "& .MuiInputBase-root": {
                  color: "common.white",
                  backgroundColor: "grey.800",
                },
                "& .MuiOutlinedInput-notchedOutline": {
                  borderColor: "grey.700",
                },
                "& .MuiInputBase-root:hover .MuiOutlinedInput-notchedOutline": {
                  borderColor: "grey.500",
                },
                "& .MuiInputBase-input::placeholder": {
                  color: "grey.400",
                  opacity: 1,
                },
              }}
            />
            <IconButton
              type="submit"
              aria-label="Post comment"
              disabled={!commentText.trim() || actionLoading || !canComment}
              color="primary"
              sx={{ width: 40, height: 40, flexShrink: 0 }}
            >
              <SendIcon />
            </IconButton>
          </Box>
        </Box>
      </Dialog>
      <Dialog
        open={commentToDelete !== null}
        onClose={() => {
          if (!actionLoading) {
            setCommentToDelete(null);
            onClearError();
          }
        }}
        sx={{
          zIndex: (theme) => theme.zIndex.modal + 2,
          "& .MuiDialog-paper": {
            backgroundColor: "grey.900",
            backgroundImage: "none",
            color: "common.white",
          },
        }}
      >
        <DialogTitle>Delete this comment?</DialogTitle>
        <DialogContent>
          <DialogContentText sx={{ color: "grey.300" }}>
            Are you sure you want to permanently delete this comment?
          </DialogContentText>
          {actionError && (
            <Typography role="alert" color="error.light" sx={{ mt: 1 }}>
              {actionError}
            </Typography>
          )}
        </DialogContent>
        <DialogActions>
          <Button
            onClick={() => {
              setCommentToDelete(null);
              onClearError();
            }}
            disabled={actionLoading}
          >
            Cancel
          </Button>
          <Button
            onClick={() => {
              if (commentToDelete === null) return;
              void onDelete(commentToDelete).then((deleted) => {
                if (deleted) setCommentToDelete(null);
              });
            }}
            color="error"
            variant="contained"
            disabled={actionLoading}
          >
            {actionLoading ? "Deleting..." : "Delete comment"}
          </Button>
        </DialogActions>
      </Dialog>
    </>
  );
}
