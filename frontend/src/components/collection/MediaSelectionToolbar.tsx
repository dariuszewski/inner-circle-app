import DeleteIcon from "@mui/icons-material/Delete";
import DeselectIcon from "@mui/icons-material/Deselect";
import DownloadIcon from "@mui/icons-material/Download";
import LogoutIcon from "@mui/icons-material/Logout";
import SelectAllIcon from "@mui/icons-material/SelectAll";
import Box from "@mui/material/Box";
import IconButton from "@mui/material/IconButton";
import Typography from "@mui/material/Typography";

type MediaSelectionToolbarProps = {
  selectedCount: number;
  visibleMediaCount: number;
  allVisibleSelected: boolean;
  onToggleAllVisible: () => void;
  onDownload: () => void;
  onDelete: () => void;
  onDone: () => void;
  downloading?: boolean;
};

const selectionIconButtonSx = {
  width: 40,
  height: 40,
  border: 1,
  borderColor: "divider",
  borderRadius: "50%",
};

export default function MediaSelectionToolbar({
  selectedCount,
  visibleMediaCount,
  allVisibleSelected,
  onToggleAllVisible,
  onDownload,
  onDelete,
  onDone,
  downloading = false,
}: MediaSelectionToolbarProps) {
  return (
    <Box
      sx={{
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        width: "100%",
      }}
    >
      <Typography variant="h6" component="p">
        {selectedCount} selected
      </Typography>
      <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
        <IconButton
          size="small"
          onClick={onToggleAllVisible}
          disabled={visibleMediaCount === 0}
          aria-label={
            allVisibleSelected
              ? "Deselect all visible media"
              : "Select all visible media"
          }
          sx={selectionIconButtonSx}
        >
          {allVisibleSelected ? <DeselectIcon /> : <SelectAllIcon />}
        </IconButton>
        <IconButton
          size="small"
          onClick={onDownload}
          disabled={selectedCount === 0 || downloading}
          aria-label="Download selected media"
          color="primary"
          sx={{
            ...selectionIconButtonSx,
            "&:not(.Mui-disabled)": { borderColor: "primary.main" },
          }}
        >
          <DownloadIcon />
        </IconButton>
        <IconButton
          size="small"
          onClick={onDelete}
          disabled={selectedCount === 0}
          aria-label="Delete selected media"
          color="error"
          sx={{
            ...selectionIconButtonSx,
            "&:not(.Mui-disabled)": { borderColor: "error.main" },
          }}
        >
          <DeleteIcon />
        </IconButton>
        <IconButton
          size="small"
          onClick={onDone}
          aria-label="Done selecting media"
          sx={selectionIconButtonSx}
        >
          <LogoutIcon />
        </IconButton>
      </Box>
    </Box>
  );
}
