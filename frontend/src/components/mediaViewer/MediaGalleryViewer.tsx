import Box from "@mui/material/Box";
import Dialog from "@mui/material/Dialog";
import { useEffect, useState } from "react";

import {
  createMediaComment,
  createMediaReaction,
  deleteMediaComment,
  deleteMediaReaction,
  fetchBlob,
} from "@/api/media";
import { useMediaDetails } from "@/hooks/useMediaDetails";
import { isProtectedMediaCached } from "@/hooks/useProtectedMedia";
import { useAuth } from "@/providers/useAuth";
import type { MediaRetrieve, ReactionType } from "@/types/collectionResponse";

import MediaGalleryComment from "./MediaGalleryComment";
import MediaGalleryFooter from "./MediaGalleryFooter";
import MediaGalleryHeader from "./MediaGalleryHeader";
import MediaGalleryNavigation from "./MediaGalleryNavigation";

type MediaGalleryViewerProps = {
  media: MediaRetrieve[];
  activeIndex: number | null;
  onClose: () => void;
  onNavigate: (index: number) => void;
  onDelete: (media: MediaRetrieve) => void;
  onSetCover: (media: MediaRetrieve) => void;
  coverImageId: number | null;
  isModerator: boolean;
};

export default function MediaGalleryViewer({
  media,
  activeIndex,
  onClose,
  onNavigate,
  onDelete,
  onSetCover,
  coverImageId,
  isModerator,
}: MediaGalleryViewerProps) {
  const auth = useAuth();

  const isOpen =
    activeIndex !== null && activeIndex >= 0 && activeIndex < media.length;
  const selectedMedia =
    isOpen && activeIndex !== null ? media[activeIndex] : null;
  const [detailsVersion, setDetailsVersion] = useState(0);
  const {
    data: details,
    isLoading: detailsLoading,
    error: detailsError,
  } = useMediaDetails(selectedMedia?.id, detailsVersion);
  const [commentsOpen, setCommentsOpen] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const canDelete =
    selectedMedia !== null &&
    (isModerator || selectedMedia.uploaded_by?.id === auth.user?.id);
  const canSetCover =
    selectedMedia !== null &&
    isModerator &&
    auth.user !== null &&
    auth.user !== undefined &&
    isProtectedMediaCached(selectedMedia.thumbnail_url, auth.user.id);
  const currentDetails =
    isOpen && details?.id === selectedMedia?.id ? details : null;
  const currentReaction = currentDetails?.reactions.find(
    (reaction) => reaction.user.id === auth.user?.id,
  );

  async function handleDownload() {
    if (!selectedMedia || !auth.accessToken) {
      setActionError("You must be signed in to download media.");
      return;
    }

    setActionError(null);

    try {
      const blob = await fetchBlob(selectedMedia.media_url, auth.accessToken);
      const downloadUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = downloadUrl;
      link.download = selectedMedia.file_path;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(downloadUrl), 0);
    } catch (error) {
      setActionError(
        error instanceof Error ? error.message : "Failed to download media",
      );
    }
  }

  async function handleReactionSelection(type: ReactionType) {
    if (!selectedMedia || !auth.accessToken || actionLoading) return;

    setActionLoading(true);
    setActionError(null);
    try {
      if (currentReaction) {
        await deleteMediaReaction({
          mediaId: selectedMedia.id,
          accessToken: auth.accessToken,
        });
        if (currentReaction.type !== type) {
          await createMediaReaction({
            mediaId: selectedMedia.id,
            type,
            accessToken: auth.accessToken,
          });
        }
      } else {
        await createMediaReaction({
          mediaId: selectedMedia.id,
          type,
          accessToken: auth.accessToken,
        });
      }
      setDetailsVersion((version) => version + 1);
    } catch (error) {
      setActionError(
        error instanceof Error ? error.message : "Failed to save reaction",
      );
    } finally {
      setActionLoading(false);
    }
  }

  async function handleCommentSubmit(content: string) {
    if (!selectedMedia || !auth.accessToken || actionLoading) return false;

    setActionLoading(true);
    setActionError(null);
    try {
      await createMediaComment({
        mediaId: selectedMedia.id,
        content,
        accessToken: auth.accessToken,
      });
      setDetailsVersion((version) => version + 1);
      return true;
    } catch (error) {
      setActionError(
        error instanceof Error ? error.message : "Failed to post comment",
      );
      return false;
    } finally {
      setActionLoading(false);
    }
  }

  async function handleCommentDelete(commentId: number) {
    if (!auth.accessToken || actionLoading) return false;

    setActionLoading(true);
    setActionError(null);
    try {
      await deleteMediaComment({ commentId, accessToken: auth.accessToken });
      setDetailsVersion((version) => version + 1);
      return true;
    } catch (error) {
      setActionError(
        error instanceof Error ? error.message : "Failed to delete comment",
      );
      return false;
    } finally {
      setActionLoading(false);
    }
  }

  useEffect(() => {
    if (!isOpen || activeIndex === null) return;
    const currentIndex = activeIndex;

    function handleKeyDown(event: KeyboardEvent) {
      const target = event.target;
      if (
        target instanceof HTMLElement &&
        (target.isContentEditable || target.closest("input, textarea"))
      ) {
        return;
      }

      if (event.key === "ArrowLeft" && currentIndex > 0) {
        event.preventDefault();
        onNavigate(currentIndex - 1);
      } else if (
        event.key === "ArrowRight" &&
        currentIndex < media.length - 1
      ) {
        event.preventDefault();
        onNavigate(currentIndex + 1);
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [activeIndex, isOpen, media.length, onNavigate]);

  return (
    <Dialog
      open={isOpen}
      onClose={onClose}
      fullScreen
      sx={{
        "& .MuiBackdrop-root": {
          backgroundColor: "rgba(3, 7, 18, 0.94)",
          backdropFilter: "blur(10px)",
        },
        "& .MuiDialog-paper": {
          m: 0,
          width: "100%",
          height: "100%",
          maxWidth: "none",
          maxHeight: "none",
          overflow: "hidden",
          backgroundColor: "transparent",
          boxShadow: "none",
        },
      }}
    >
      {selectedMedia && activeIndex !== null && (
        <>
          <Box
            sx={{
              position: "relative",
              width: "100%",
              height: "100%",
              display: "flex",
              flexDirection: "column",
              px: { xs: 0, sm: 4 },
              pt: { xs: "max(env(safe-area-inset-top, 0px), 4px)", sm: 2 },
              pb: { xs: "max(env(safe-area-inset-bottom, 0px), 4px)", sm: 2 },
            }}
          >
            <MediaGalleryHeader
              currentIndex={activeIndex}
              total={media.length}
              canDelete={canDelete}
              canSetCover={canSetCover}
              isCurrentCover={selectedMedia.id === coverImageId}
              onDownload={() => void handleDownload()}
              onDelete={() => onDelete(selectedMedia)}
              onSetCover={() => onSetCover(selectedMedia)}
              onClose={onClose}
            />

            <MediaGalleryNavigation
              media={media}
              activeIndex={activeIndex}
              onNavigate={onNavigate}
            />

            <MediaGalleryFooter
              media={selectedMedia}
              details={currentDetails}
              currentUserId={auth.user?.id}
              detailsLoading={detailsLoading}
              detailsError={detailsError}
              actionLoading={actionLoading}
              actionError={actionError}
              commentsOpen={commentsOpen}
              onReaction={handleReactionSelection}
              onOpenComments={() => setCommentsOpen(true)}
            />
          </Box>
          <MediaGalleryComment
            open={commentsOpen}
            media={selectedMedia}
            details={currentDetails}
            detailsLoading={detailsLoading}
            detailsError={detailsError}
            actionLoading={actionLoading}
            actionError={actionError}
            currentUserId={auth.user?.id}
            canComment={Boolean(auth.accessToken)}
            onClose={() => setCommentsOpen(false)}
            onClearError={() => setActionError(null)}
            onSubmit={handleCommentSubmit}
            onDelete={handleCommentDelete}
          />
        </>
      )}
    </Dialog>
  );
}
