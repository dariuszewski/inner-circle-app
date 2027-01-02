import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import CircularProgress from "@mui/material/CircularProgress";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";
import FormControlLabel from "@mui/material/FormControlLabel";
import IconButton from "@mui/material/IconButton";
import Pagination from "@mui/material/Pagination";
import Radio from "@mui/material/Radio";
import RadioGroup from "@mui/material/RadioGroup";
import Typography from "@mui/material/Typography";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { useParams } from "react-router";

import {
  deleteCollection,
  leaveCollection,
  updateCollection,
} from "@/api/collection";
import {
  deleteMedia,
  deleteMediaBulk,
  downloadMediaBulk,
  uploadMedia,
} from "@/api/media";
import CollectionItem from "@/components/collection/CollectionItem";
import CollectionMenu from "@/components/collection/CollectionMenu";
import EditCollectionDialog from "@/components/collection/EditCollectionDialog";
import InviteDialog from "@/components/collection/InviteDialog";
import MediaFilterBar from "@/components/collection/MediaFilterBar";
import MediaSelectionToolbar from "@/components/collection/MediaSelectionToolbar";
import MembersSummary from "@/components/collection/MembersSummary";
import MediaGalleryViewer from "@/components/mediaViewer/MediaGalleryViewer";
import SlidingSnackbar from "@/components/shared/SlidingSnackbar";
import { useCollection } from "@/hooks/useCollection";
import { useAuth } from "@/providers/useAuth";
import { groupChatPath } from "@/types/chat";
import { defaultMediaFilters, type MediaFilters } from "@/types/mediaFilters";

function CollectionPage() {
  const { collectionId } = useParams<{ collectionId: string }>();
  const auth = useAuth();
  const navigate = useNavigate();
  const [filters, setFilters] = useState<MediaFilters>(defaultMediaFilters);
  const {
    data: collection,
    isLoading: loading,
    error,
    refetch,
  } = useCollection(collectionId, filters);
  const [uploading, setUploading] = useState(false);
  const [uploadElapsedSeconds, setUploadElapsedSeconds] = useState(0);
  const [mediaPage, setMediaPage] = useState(1);
  const [activeMediaIndex, setActiveMediaIndex] = useState<number | null>(null);
  const [mediaToDelete, setMediaToDelete] = useState<{ id: number } | null>(
    null,
  );
  const [deletingMedia, setDeletingMedia] = useState(false);
  const [inviteDialogOpen, setInviteDialogOpen] = useState(false);
  const [editDialogOpen, setEditDialogOpen] = useState(false);
  const [leaveDialogOpen, setLeaveDialogOpen] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [bulkDeleteDialogOpen, setBulkDeleteDialogOpen] = useState(false);
  const [deletingBulkMedia, setDeletingBulkMedia] = useState(false);
  const [downloadingBulkMedia, setDownloadingBulkMedia] = useState(false);
  const [deletingCollection, setDeletingCollection] = useState(false);
  const [keepMedia, setKeepMedia] = useState(true);
  const [filterBarOpen, setFilterBarOpen] = useState(false);
  const [selectionMode, setSelectionMode] = useState(false);
  const [selectedMediaIds, setSelectedMediaIds] = useState<Set<number>>(
    new Set(),
  );
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [snackbar, setSnackbar] = useState<{
    message: string;
    severity: "success" | "danger";
  } | null>(null);

  useEffect(() => {
    if (!uploading) return;

    const startedAt = Date.now();
    const timer = window.setInterval(() => {
      setUploadElapsedSeconds(Math.floor((Date.now() - startedAt) / 1000));
    }, 250);

    return () => window.clearInterval(timer);
  }, [uploading]);

  if (loading) {
    return (
      <Box sx={{ display: "flex", justifyContent: "center", mt: 4 }}>
        <CircularProgress />
      </Box>
    );
  }

  if (error) {
    return (
      <Typography color="error">Failed to load collection: {error}</Typography>
    );
  }

  const handleMediaSelect = async (
    event: React.ChangeEvent<HTMLInputElement>,
  ) => {
    const files = Array.from(event.target.files ?? []);

    if (!files.length || !collectionId || !auth.accessToken) {
      return;
    }

    try {
      setUploadElapsedSeconds(0);
      setUploading(true);
      setSnackbar(null);

      const uploaded = await uploadMedia({
        collectionId,
        files,
        accessToken: auth.accessToken,
      });

      setSnackbar({
        message: `${uploaded.length} file${uploaded.length === 1 ? "" : "s"} uploaded successfully`,
        severity: "success",
      });
      await refetch();
    } catch (error) {
      setSnackbar({
        message:
          error instanceof Error ? error.message : "Failed to upload media",
        severity: "danger",
      });
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  };

  const handleMediaDelete = async () => {
    if (!mediaToDelete || !auth.accessToken) {
      return;
    }

    try {
      setDeletingMedia(true);
      await deleteMedia({
        mediaId: mediaToDelete.id,
        accessToken: auth.accessToken,
      });
      setActiveMediaIndex(null);
      setMediaToDelete(null);
      setSelectionMode(false);
      setSelectedMediaIds(new Set());
      setSnackbar({
        message: "Media deleted permanently.",
        severity: "success",
      });
      if (visibleMedia.length === 1 && mediaPage > 1) {
        setMediaPage(mediaPage - 1);
      }
      await refetch();
    } catch (error) {
      setSnackbar({
        message:
          error instanceof Error ? error.message : "Failed to delete media.",
        severity: "danger",
      });
    } finally {
      setDeletingMedia(false);
    }
  };

  const handleSetCover = async (item: { id: number }) => {
    if (!collectionId || !auth.accessToken) {
      return;
    }

    try {
      await updateCollection({
        collectionId,
        coverImageId: item.id,
        accessToken: auth.accessToken,
      });
      setSnackbar({ message: "Cover image updated.", severity: "success" });
      await refetch();
    } catch (error) {
      setSnackbar({
        message:
          error instanceof Error ? error.message : "Failed to set cover image.",
        severity: "danger",
      });
    }
  };

  const handleLeaveCollection = async () => {
    if (!collectionId) {
      setLeaveDialogOpen(false);
      setSnackbar({
        message: "Collection is unavailable.",
        severity: "danger",
      });
      return;
    }
    if (!auth.accessToken) {
      setLeaveDialogOpen(false);
      setSnackbar({ message: "Please sign in again.", severity: "danger" });
      return;
    }

    try {
      setLeaving(true);
      await leaveCollection({
        collectionId,
        accessToken: auth.accessToken,
        keepMedia,
      });
      navigate("/collections", {
        replace: true,
        state: { flashMessage: "Successfully left the collection." },
      });
    } catch (error) {
      setLeaveDialogOpen(false);
      setSnackbar({
        message:
          error instanceof Error
            ? error.message
            : "Failed to leave collection.",
        severity: "danger",
      });
    } finally {
      setLeaving(false);
    }
  };

  const handleDeleteCollection = async () => {
    if (!collectionId || !auth.accessToken) {
      setDeleteDialogOpen(false);
      setSnackbar({ message: "Please sign in again.", severity: "danger" });
      return;
    }

    try {
      setDeletingCollection(true);
      await deleteCollection({ collectionId, accessToken: auth.accessToken });
      navigate("/collections", {
        replace: true,
        state: { flashMessage: "Collection deleted permanently." },
      });
    } catch (error) {
      setDeleteDialogOpen(false);
      setSnackbar({
        message:
          error instanceof Error
            ? error.message
            : "Failed to delete collection.",
        severity: "danger",
      });
    } finally {
      setDeletingCollection(false);
    }
  };

  const media = collection?.media ?? [];
  const isModerator = collection?.current_user_role === "moderator";
  const isOwner =
    collection?.created_by_id != null &&
    collection.created_by_id === auth.user?.id;
  const mediaPageSize = 16;
  const mediaPageCount = Math.ceil(media.length / mediaPageSize);
  const visibleMedia = media.slice(
    (mediaPage - 1) * mediaPageSize,
    mediaPage * mediaPageSize,
  );

  const enterSelectionMode = () => setSelectionMode(true);

  const toggleMediaSelection = (mediaId: number) => {
    setSelectedMediaIds((current) => {
      const next = new Set(current);
      if (next.has(mediaId)) {
        next.delete(mediaId);
      } else {
        next.add(mediaId);
      }
      return next;
    });
  };

  const exitSelectionMode = () => {
    setSelectionMode(false);
    setSelectedMediaIds(new Set());
  };

  const visibleMediaIds = visibleMedia.map((item) => item.id);
  const allVisibleSelected =
    visibleMediaIds.length > 0 &&
    visibleMediaIds.every((mediaId) => selectedMediaIds.has(mediaId));

  const toggleAllVisibleMedia = () => {
    setSelectedMediaIds((current) => {
      const next = new Set(current);
      if (allVisibleSelected) {
        visibleMediaIds.forEach((mediaId) => next.delete(mediaId));
      } else {
        visibleMediaIds.forEach((mediaId) => next.add(mediaId));
      }
      return next;
    });
  };

  const handleBulkDownload = async () => {
    if (!auth.accessToken || !collectionId || selectedMediaIds.size === 0)
      return;

    try {
      setDownloadingBulkMedia(true);
      const blob = await downloadMediaBulk({
        collectionId,
        mediaIds: Array.from(selectedMediaIds),
        accessToken: auth.accessToken,
      });
      const downloadUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = downloadUrl;
      link.download = "media-bulk.zip";
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(downloadUrl), 0);

      setSnackbar({
        message: "Selected media downloaded.",
        severity: "success",
      });
    } catch (error) {
      setSnackbar({
        message:
          error instanceof Error ? error.message : "Failed to download media.",
        severity: "danger",
      });
    } finally {
      setDownloadingBulkMedia(false);
    }
  };

  const handleBulkDelete = () => {
    setBulkDeleteDialogOpen(true);
  };

  const nonDeletableMediaCount = media.filter(
    (item) =>
      selectedMediaIds.has(item.id) &&
      !isModerator &&
      item.uploaded_by?.id !== auth.user?.id,
  ).length;
  const deletableMediaCount = selectedMediaIds.size - nonDeletableMediaCount;

  const handleBulkDeleteConfirm = async () => {
    if (!auth.accessToken || !collectionId || selectedMediaIds.size === 0) {
      return;
    }

    try {
      setDeletingBulkMedia(true);
      const result = await deleteMediaBulk({
        collectionId,
        mediaIds: Array.from(selectedMediaIds),
        accessToken: auth.accessToken,
      });
      setBulkDeleteDialogOpen(false);
      setSelectedMediaIds(new Set());
      setSnackbar({
        message: result.detail,
        severity: "success",
      });
      await refetch();
    } catch (error) {
      setSnackbar({
        message:
          error instanceof Error ? error.message : "Failed to delete media.",
        severity: "danger",
      });
    } finally {
      setDeletingBulkMedia(false);
    }
  };

  return (
    <Box>
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          mb: 0.5,
        }}
      >
        {selectionMode ? (
          <MediaSelectionToolbar
            selectedCount={selectedMediaIds.size}
            visibleMediaCount={visibleMediaIds.length}
            allVisibleSelected={allVisibleSelected}
            onToggleAllVisible={toggleAllVisibleMedia}
            onDownload={handleBulkDownload}
            onDelete={handleBulkDelete}
            onDone={exitSelectionMode}
            downloading={downloadingBulkMedia}
          />
        ) : (
          <>
            <Box
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 1,
              }}
            >
              <IconButton onClick={() => navigate(-1)} aria-label="go back">
                <ArrowBackIcon />
              </IconButton>

              <Typography variant="h5" component="h1">
                {collection?.name}
              </Typography>
            </Box>

            <CollectionMenu
              isModerator={isModerator}
              isOwner={isOwner}
              uploading={uploading}
              onEdit={() => setEditDialogOpen(true)}
              onToggleFilters={() => setFilterBarOpen((open) => !open)}
              onToggleSelectionMode={enterSelectionMode}
              onAddMedia={() => fileInputRef.current?.click()}
              onInvite={() => setInviteDialogOpen(true)}
              onOpenChat={() => navigate(groupChatPath(Number(collectionId)))}
              onLeave={() => {
                setKeepMedia(true);
                setLeaveDialogOpen(true);
              }}
              onDelete={() => setDeleteDialogOpen(true)}
            />
          </>
        )}
        <input
          ref={fileInputRef}
          type="file"
          multiple
          hidden
          onChange={handleMediaSelect}
        />
      </Box>

      {uploading && (
        <Box
          role="status"
          aria-live="polite"
          sx={{
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 1,
            mt: 1.5,
          }}
        >
          <CircularProgress size={18} />
          <Typography variant="body2">
            Uploading... {Math.floor(uploadElapsedSeconds / 60)}:
            {String(uploadElapsedSeconds % 60).padStart(2, "0")}
          </Typography>
        </Box>
      )}

      {downloadingBulkMedia && (
        <Box
          role="status"
          aria-live="polite"
          sx={{
            display: "flex",
            justifyContent: "center",
            mt: 1.5,
          }}
        >
          <Typography variant="body2">Preparing package...</Typography>
        </Box>
      )}

      {collection && (
        <MembersSummary
          count={collection.members_count}
          members={collection.members}
          ownerId={collection.created_by_id}
          itemsCount={collection.media.length}
        />
      )}
      <MediaFilterBar
        open={filterBarOpen}
        value={filters}
        onChange={(next) => {
          setFilters(next);
          setMediaPage(1);
          setSelectionMode(false);
          setSelectedMediaIds(new Set());
        }}
        members={collection?.members ?? []}
        onHide={() => setFilterBarOpen(false)}
      />
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: {
            xs: "repeat(4, minmax(0, 1fr))",
            sm: "repeat(4, minmax(0, 1fr))",
            md: "repeat(4, minmax(0, 1fr))",
          },
          gap: 1,
          mt: 2,
        }}
      >
        {visibleMedia.map((item) => (
          <CollectionItem
            key={item.id}
            src={item.thumbnail_url}
            fallbackSrc={item.media_url}
            alt={`Collection media ${item.id}`}
            mediaType={item.media_type}
            selectionMode={selectionMode}
            selected={selectedMediaIds.has(item.id)}
            onEnterSelectionMode={enterSelectionMode}
            onToggleSelected={() => toggleMediaSelection(item.id)}
            onClick={() => {
              const index = media.findIndex(
                (mediaItem) => mediaItem.id === item.id,
              );
              if (index !== -1) setActiveMediaIndex(index);
            }}
          />
        ))}
      </Box>
      <MediaGalleryViewer
        media={media}
        activeIndex={activeMediaIndex}
        onClose={() => setActiveMediaIndex(null)}
        onNavigate={setActiveMediaIndex}
        onDelete={(item) => setMediaToDelete({ id: item.id })}
        onSetCover={handleSetCover}
        coverImageId={collection?.cover_image?.id ?? null}
        isModerator={isModerator}
      />
      {mediaPageCount > 1 && (
        <Box sx={{ display: "flex", justifyContent: "center", mt: 2 }}>
          <Pagination
            count={mediaPageCount}
            page={mediaPage}
            onChange={(_, value) => {
              setMediaPage(value);
              setSelectionMode(false);
              setSelectedMediaIds(new Set());
            }}
            color="primary"
          />
        </Box>
      )}

      <Dialog
        open={leaveDialogOpen}
        onClose={() => !leaving && setLeaveDialogOpen(false)}
      >
        <DialogTitle>Leave this collection?</DialogTitle>
        <DialogContent>
          {collection?.members_count !== 1 && (
            <>
              <DialogContentText>
                What should happen to your uploaded media?
              </DialogContentText>
              <RadioGroup
                aria-label="Your uploaded media"
                value={keepMedia ? "keep" : "delete"}
                onChange={(event) =>
                  setKeepMedia(event.target.value === "keep")
                }
              >
                <FormControlLabel
                  value="keep"
                  control={<Radio />}
                  label="Keep my uploaded media in the collection"
                  disabled={leaving}
                />
                <FormControlLabel
                  value="delete"
                  control={<Radio />}
                  label="Permanently delete my uploaded media"
                  disabled={leaving}
                />
              </RadioGroup>
            </>
          )}
          <DialogContentText>
            {collection?.members_count === 1
              ? "You are the last member. The collection and all its media will be permanently deleted."
              : "If you are the last member when you leave, the collection and all its media will be permanently deleted, regardless of your choice."}
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setLeaveDialogOpen(false)} disabled={leaving}>
            Cancel
          </Button>
          <Button
            onClick={handleLeaveCollection}
            color="error"
            variant="contained"
            disabled={leaving}
          >
            {leaving ? "Leaving..." : "Leave collection"}
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog
        open={deleteDialogOpen}
        onClose={() => !deletingCollection && setDeleteDialogOpen(false)}
      >
        <DialogTitle>Delete this collection?</DialogTitle>
        <DialogContent>
          <DialogContentText>
            This action is irreversible. The collection and all media in it,
            including uploads from other members, will be permanently deleted.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button
            onClick={() => setDeleteDialogOpen(false)}
            disabled={deletingCollection}
          >
            Cancel
          </Button>
          <Button
            onClick={handleDeleteCollection}
            color="error"
            variant="contained"
            disabled={deletingCollection}
          >
            {deletingCollection ? "Deleting..." : "Delete permanently"}
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog
        open={bulkDeleteDialogOpen}
        onClose={() => setBulkDeleteDialogOpen(false)}
      >
        <DialogTitle>Delete selected media?</DialogTitle>
        <DialogContent>
          {deletableMediaCount > 0 && (
            <DialogContentText sx={{ color: "error.main", fontWeight: "bold" }}>
              {deletableMediaCount} selected file
              {deletableMediaCount === 1 ? "" : "s"} will be permanently
              deleted.
            </DialogContentText>
          )}
          {nonDeletableMediaCount > 0 && (
            <DialogContentText
              sx={{
                mt: 1,
                color: "text.secondary",
                fontSize: "0.875rem",
              }}
            >
              You don't have permission to delete {nonDeletableMediaCount}{" "}
              remaining file{nonDeletableMediaCount === 1 ? "" : "s"}.
            </DialogContentText>
          )}
        </DialogContent>
        <DialogActions>
          <Button
            onClick={() => setBulkDeleteDialogOpen(false)}
            disabled={deletingBulkMedia}
          >
            Cancel
          </Button>
          <Button
            onClick={handleBulkDeleteConfirm}
            color="error"
            variant="contained"
            disabled={selectedMediaIds.size === 0 || deletingBulkMedia}
          >
            {deletingBulkMedia ? "Deleting..." : "Delete"}
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog
        open={mediaToDelete !== null}
        onClose={() => !deletingMedia && setMediaToDelete(null)}
      >
        <DialogTitle>Delete this media?</DialogTitle>
        <DialogContent>
          <DialogContentText>
            This action is irreversible. The media will be permanently deleted.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button
            onClick={() => setMediaToDelete(null)}
            disabled={deletingMedia}
          >
            Cancel
          </Button>
          <Button
            onClick={handleMediaDelete}
            color="error"
            variant="contained"
            disabled={deletingMedia}
          >
            {deletingMedia ? "Deleting..." : "Delete permanently"}
          </Button>
        </DialogActions>
      </Dialog>

      {editDialogOpen && collection && (
        <EditCollectionDialog
          open={editDialogOpen}
          collectionId={collection.id}
          initialName={collection.name}
          initialDescription={collection.description}
          onClose={() => setEditDialogOpen(false)}
          onSaved={refetch}
        />
      )}

      {inviteDialogOpen && collection && (
        <InviteDialog
          open={inviteDialogOpen}
          collectionId={collection.id}
          onClose={() => setInviteDialogOpen(false)}
        />
      )}

      <SlidingSnackbar
        open={snackbar !== null}
        message={snackbar?.message}
        severity={snackbar?.severity ?? "info"}
        onClose={() => setSnackbar(null)}
      />
    </Box>
  );
}

export default CollectionPage;
