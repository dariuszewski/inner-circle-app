import AddIcon from "@mui/icons-material/Add";
import FilterAltIcon from "@mui/icons-material/FilterAlt";
import {
  Box,
  Button,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Pagination,
  TextField,
  Typography,
} from "@mui/material";
import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router";

import { createCollection } from "@/api/collection";
import CollectionListFilterBar from "@/components/collections/CollectionListFilterBar";
import CollectionListItemCard from "@/components/collections/CollectionListItemCard";
import CustomIconButton from "@/components/shared/CustomIconButton";
import SlidingSnackbar from "@/components/shared/SlidingSnackbar";
import { useCollections } from "@/hooks/useCollections";
import { useUsers } from "@/hooks/useUsers";
import { useAuth } from "@/providers/useAuth";
import {
  type CollectionFilters,
  defaultCollectionFilters,
} from "@/types/collectionFilters";

export default function CollectionListPage() {
  const auth = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const navigationState: unknown = location.state;
  const flashMessage =
    typeof navigationState === "object" &&
    navigationState !== null &&
    "flashMessage" in navigationState &&
    typeof navigationState.flashMessage === "string"
      ? navigationState.flashMessage
      : null;
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState<CollectionFilters>(
    defaultCollectionFilters,
  );
  const { data, isLoading, error, refetch } = useCollections(page, filters);
  const [filterBarOpen, setFilterBarOpen] = useState(false);
  const { users: members, isLoading: membersLoading } = useUsers(filterBarOpen);
  const [loading, setLoading] = useState(false);
  const [open, setOpen] = useState(false);
  const [snackbar, setSnackbar] = useState<{
    message: string;
    severity: "success" | "danger";
  } | null>(() =>
    flashMessage ? { message: flashMessage, severity: "success" } : null,
  );
  const [collectionTitle, setCollectionTitle] = useState("");
  const [collectionDescription, setCollectionDescription] = useState("");
  // Sorting never hides collections, so it doesn't count as filtering.
  const isFiltering = Boolean(
    filters.search.trim() ||
    filters.from ||
    filters.to ||
    filters.memberIds.length,
  );

  useEffect(() => {
    if (flashMessage) {
      navigate(`${location.pathname}${location.search}${location.hash}`, {
        replace: true,
        state: null,
      });
    }
  }, [
    flashMessage,
    location.pathname,
    location.search,
    location.hash,
    navigate,
  ]);

  const handleOpen = () => {
    setOpen(true);
  };

  const handleClose = () => {
    setOpen(false);
    setCollectionTitle("");
    setCollectionDescription("");
  };

  const handleSubmit = async () => {
    try {
      setSnackbar(null);
      setLoading(true);
      await createCollection({
        name: collectionTitle,
        description: collectionDescription,
        accessToken: auth.accessToken,
      });
      await refetch();
    } catch (error) {
      setSnackbar({
        message:
          error instanceof Error ? error.message : "An unknown error occurred",
        severity: "danger",
      });
    } finally {
      setLoading(false);
      handleClose();
    }
  };

  const snackbarElement = (
    <SlidingSnackbar
      open={snackbar !== null}
      message={snackbar?.message}
      severity={snackbar?.severity ?? "info"}
      onClose={() => setSnackbar(null)}
    />
  );

  if (isLoading || loading) {
    return (
      <>
        <Box sx={{ display: "flex", justifyContent: "center", mt: 4 }}>
          <CircularProgress />
        </Box>
        {snackbarElement}
      </>
    );
  }

  if (error) {
    return (
      <>
        <Typography color="error">
          Failed to load collections: {error}
        </Typography>
        {snackbarElement}
      </>
    );
  }

  return (
    <Box sx={{ textAlign: "left" }}>
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          mb: 2,
        }}
      >
        <Typography variant="h5" component="h1">
          My Collections ({data?.total_items ?? 0})
        </Typography>

        <Box sx={{ display: "flex", alignItems: "center", gap: 0.5 }}>
          <CustomIconButton
            onClick={() => setFilterBarOpen(!filterBarOpen)}
            ariaLabel="filter collections"
          >
            <FilterAltIcon />
          </CustomIconButton>

          <CustomIconButton onClick={handleOpen} ariaLabel="add collection">
            <AddIcon />
          </CustomIconButton>
        </Box>
      </Box>

      <CollectionListFilterBar
        open={filterBarOpen}
        value={filters}
        onChange={(next) => {
          setFilters(next);
          setPage(1);
        }}
        onHide={() => setFilterBarOpen(false)}
        members={members}
        membersLoading={membersLoading}
      />

      {data?.total_items === 0 ? (
        <Box
          sx={{
            mt: 3,
            mb: 3,
            p: 4,
            border: "1px solid",
            borderColor: "divider",
            borderRadius: 2,
            textAlign: "center",
            bgcolor: "background.paper",
          }}
        >
          <Typography variant="h6" sx={{ mb: 1, color: "primary.main" }}>
            {isFiltering ? "No matching collections" : "No collections yet"}
          </Typography>

          <Typography variant="body2">
            {isFiltering
              ? "Try changing or resetting your filters."
              : "Press the “+” button to create your first collection."}
          </Typography>
        </Box>
      ) : (
        <>
          {data?.items?.map((collection) => (
            <CollectionListItemCard
              key={collection.id}
              id={collection.id}
              title={collection.name}
              body={collection.description}
              imageSrc={
                collection.cover_image?.media_type === "pdf" ||
                collection.cover_image?.media_type === "video"
                  ? collection.cover_image.thumbnail_url
                  : collection.cover_image?.media_url
              }
              itemsCount={collection.number_items}
              membersCount={collection.number_members}
            />
          ))}
        </>
      )}
      {data && data.total_pages > 1 && (
        <Box sx={{ display: "flex", justifyContent: "center", mt: 2 }}>
          <Pagination
            count={data.total_pages}
            page={page}
            onChange={(_, value) => setPage(value)}
            color="primary"
          />
        </Box>
      )}

      <Dialog open={open} onClose={handleClose} fullWidth>
        <DialogTitle>Create Collection</DialogTitle>

        <DialogContent>
          <TextField
            required
            fullWidth
            label="Title"
            value={collectionTitle}
            onChange={(e) => setCollectionTitle(e.target.value)}
            sx={{ mt: 1 }}
          />
          <TextField
            fullWidth
            label="Description"
            value={collectionDescription}
            onChange={(e) => setCollectionDescription(e.target.value)}
            sx={{ mt: 1 }}
          />
        </DialogContent>

        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button onClick={handleClose} color="inherit">
            Cancel
          </Button>

          <Button
            variant="contained"
            onClick={handleSubmit}
            disabled={!collectionTitle.trim()}
          >
            Create
          </Button>
        </DialogActions>
      </Dialog>

      {snackbarElement}
    </Box>
  );
}
