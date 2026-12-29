import DeleteIcon from "@mui/icons-material/Delete";
import DownloadIcon from "@mui/icons-material/Download";
import ListIcon from "@mui/icons-material/List";
import StarBorderIcon from "@mui/icons-material/StarBorder";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";
import IconButton from "@mui/material/IconButton";
import ListItemIcon from "@mui/material/ListItemIcon";
import Menu from "@mui/material/Menu";
import MenuItem from "@mui/material/MenuItem";
import { useState } from "react";

type MediaGalleryActionsProps = {
  canDelete: boolean;
  canSetCover: boolean;
  isCurrentCover: boolean;
  onDownload: () => void;
  onDelete: () => void;
  onSetCover: () => void;
};

export default function MediaGalleryActions({
  canDelete,
  canSetCover,
  isCurrentCover,
  onDownload,
  onDelete,
  onSetCover,
}: MediaGalleryActionsProps) {
  const [menuAnchor, setMenuAnchor] = useState<HTMLElement | null>(null);
  const [coverConfirmOpen, setCoverConfirmOpen] = useState(false);

  return (
    <>
      <IconButton
        aria-label="Media actions"
        disableRipple
        onClick={(event) => setMenuAnchor(event.currentTarget)}
        sx={{
          color: "common.white",
          backgroundColor: "transparent",
          "&:hover": { backgroundColor: "transparent" },
          "&:active": { backgroundColor: "transparent" },
        }}
      >
        <ListIcon />
      </IconButton>
      <Menu
        anchorEl={menuAnchor}
        open={Boolean(menuAnchor)}
        onClose={() => setMenuAnchor(null)}
        slotProps={{
          paper: {
            sx: {
              backgroundColor: "grey.900",
              backgroundImage: "none",
              color: "common.white",
              "& .MuiMenuItem-root:hover": {
                backgroundColor: "grey.800",
              },
            },
          },
        }}
      >
        <MenuItem
          onClick={() => {
            setMenuAnchor(null);
            onDownload();
          }}
        >
          <ListItemIcon sx={{ color: "inherit" }}>
            <DownloadIcon fontSize="small" />
          </ListItemIcon>
          Download
        </MenuItem>
        {canSetCover && (
          <MenuItem
            disabled={isCurrentCover}
            onClick={() => {
              setMenuAnchor(null);
              setCoverConfirmOpen(true);
            }}
          >
            <ListItemIcon sx={{ color: "inherit" }}>
              <StarBorderIcon fontSize="small" />
            </ListItemIcon>
            {isCurrentCover ? "Current cover image" : "Set as cover image"}
          </MenuItem>
        )}
        {canDelete && (
          <MenuItem
            onClick={() => {
              setMenuAnchor(null);
              onDelete();
            }}
            sx={{ color: "error.light" }}
          >
            <ListItemIcon sx={{ color: "inherit" }}>
              <DeleteIcon fontSize="small" />
            </ListItemIcon>
            Delete
          </MenuItem>
        )}
      </Menu>
      <Dialog
        open={coverConfirmOpen}
        onClose={() => setCoverConfirmOpen(false)}
      >
        <DialogTitle>Set as cover image?</DialogTitle>
        <DialogContent>
          <DialogContentText>
            This thumbnail will replace the current cover image of the
            collection.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setCoverConfirmOpen(false)}>Cancel</Button>
          <Button
            variant="contained"
            onClick={() => {
              setCoverConfirmOpen(false);
              onSetCover();
            }}
          >
            Set as cover
          </Button>
        </DialogActions>
      </Dialog>
    </>
  );
}
