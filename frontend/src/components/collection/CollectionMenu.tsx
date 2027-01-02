import AddPhotoAlternateIcon from "@mui/icons-material/AddPhotoAlternate";
import DeleteOutlinedIcon from "@mui/icons-material/DeleteOutlined";
import EditIcon from "@mui/icons-material/Edit";
import FilterAltIcon from "@mui/icons-material/FilterAlt";
import LogoutIcon from "@mui/icons-material/Logout";
import MoreVertIcon from "@mui/icons-material/MoreVert";
import PersonAddAltIcon from "@mui/icons-material/PersonAddAlt";
import SelectAllIcon from "@mui/icons-material/SelectAll";
import SendOutlinedIcon from "@mui/icons-material/SendOutlined";
import Box from "@mui/material/Box";
import Popover from "@mui/material/Popover";
import { useState } from "react";

import CustomIconButton from "@/components/shared/CustomIconButton";

type CollectionMenuProps = {
  isModerator: boolean;
  isOwner: boolean;
  uploading: boolean;
  onEdit: () => void;
  onToggleFilters: () => void;
  onToggleSelectionMode: () => void;
  onAddMedia: () => void;
  onInvite: () => void;
  onOpenChat: () => void;
  onLeave: () => void;
  onDelete: () => void;
};

const dangerButtonSx = {
  backgroundColor: "error.main",
  color: "error.contrastText",
  "&:hover": { backgroundColor: "error.dark" },
};

export default function CollectionMenu({
  isModerator,
  isOwner,
  uploading,
  onEdit,
  onToggleFilters,
  onToggleSelectionMode,
  onAddMedia,
  onInvite,
  onOpenChat,
  onLeave,
  onDelete,
}: CollectionMenuProps) {
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);

  function runAction(action: () => void) {
    setAnchor(null);
    action();
  }

  return (
    <>
      <CustomIconButton
        id="collection-controls-button"
        ariaLabel="collection controls"
        aria-haspopup="dialog"
        aria-expanded={Boolean(anchor)}
        aria-controls={anchor ? "collection-controls-menu" : undefined}
        onClick={(event) => setAnchor(event.currentTarget)}
      >
        <MoreVertIcon />
      </CustomIconButton>
      <Popover
        anchorEl={anchor}
        open={Boolean(anchor)}
        onClose={() => setAnchor(null)}
        anchorOrigin={{ vertical: "bottom", horizontal: "center" }}
        transformOrigin={{ vertical: "top", horizontal: "center" }}
        marginThreshold={8}
        slotProps={{
          paper: {
            id: "collection-controls-menu",
            role: "dialog",
            "aria-label": "Collection controls",
            sx: {
              borderRadius: 999,
              mt: 0.5,
              background: (theme) => theme.palette.background.paper,
            },
          },
        }}
      >
        <Box sx={{ display: "flex", flexDirection: "column", gap: 1, p: 1 }}>
          {isModerator && (
            <CustomIconButton
              ariaLabel="update"
              onClick={() => runAction(onEdit)}
            >
              <EditIcon />
            </CustomIconButton>
          )}
          <CustomIconButton
            ariaLabel="sort and filter"
            onClick={() => runAction(onToggleFilters)}
          >
            <FilterAltIcon />
          </CustomIconButton>
          <CustomIconButton
            ariaLabel="select media"
            onClick={() => runAction(onToggleSelectionMode)}
          >
            <SelectAllIcon />
          </CustomIconButton>
          <CustomIconButton
            ariaLabel="add media"
            isLoading={uploading}
            onClick={() => runAction(onAddMedia)}
          >
            <AddPhotoAlternateIcon />
          </CustomIconButton>
          <CustomIconButton
            ariaLabel="invite members"
            onClick={() => runAction(onInvite)}
          >
            <PersonAddAltIcon />
          </CustomIconButton>
          <CustomIconButton
            ariaLabel="group chat"
            onClick={() => runAction(onOpenChat)}
          >
            <SendOutlinedIcon />
          </CustomIconButton>
          <CustomIconButton
            ariaLabel="leave collection"
            onClick={() => runAction(onLeave)}
            sx={dangerButtonSx}
          >
            <LogoutIcon />
          </CustomIconButton>
          {isOwner && (
            <CustomIconButton
              ariaLabel="delete collection"
              onClick={() => runAction(onDelete)}
              sx={dangerButtonSx}
            >
              <DeleteOutlinedIcon />
            </CustomIconButton>
          )}
        </Box>
      </Popover>
    </>
  );
}
