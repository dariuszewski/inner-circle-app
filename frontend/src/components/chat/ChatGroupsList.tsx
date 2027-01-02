import GroupIcon from "@mui/icons-material/Group";
import {
  Alert,
  Avatar,
  Box,
  Button,
  CircularProgress,
  List,
  ListItem,
  ListItemButton,
  ListItemText,
  Typography,
} from "@mui/material";

import UnreadDot from "@/components/chat/UnreadDot";
import { useCollections } from "@/hooks/useCollections";
import { useChat } from "@/providers/chat-context";
import { defaultCollectionFilters } from "@/types/collectionFilters";

// Backend maximum for per_page.
const MAX_GROUPS = 50;

export default function ChatGroupsList({
  onSelect,
}: {
  onSelect: (collectionId: number) => void;
}) {
  const { unread: unreadChats } = useChat();
  const { data, error, refetch } = useCollections(
    1,
    defaultCollectionFilters,
    MAX_GROUPS,
  );

  if (error) {
    return (
      <Alert
        severity="error"
        sx={{ mt: 2 }}
        action={
          <Button color="inherit" size="small" onClick={() => void refetch()}>
            Retry
          </Button>
        }
      >
        Couldn&apos;t load groups.
      </Alert>
    );
  }

  if (!data) {
    return (
      <Box sx={{ display: "flex", justifyContent: "center", mt: 2 }}>
        <CircularProgress size={24} aria-label="Loading groups" />
      </Box>
    );
  }

  if (!data.items.length) {
    return (
      <Typography color="text.secondary" sx={{ mt: 2 }}>
        Join a collection to get a group chat.
      </Typography>
    );
  }

  return (
    <List aria-label="Group chats" sx={{ maxHeight: 360, overflowY: "auto" }}>
      {data.items.map((collection) => {
        const unread = unreadChats.collection_ids.includes(collection.id);

        return (
          <ListItem key={collection.id} disablePadding>
            <ListItemButton
              onClick={() => onSelect(collection.id)}
              sx={{
                gap: 1.5,
                px: 1,
                borderRadius: 1,
                "&:hover": { backgroundColor: "grey.800" },
              }}
            >
              <Avatar>
                <GroupIcon />
              </Avatar>
              <ListItemText
                primary={collection.name}
                secondary={`${collection.number_members} ${
                  collection.number_members === 1 ? "member" : "members"
                }`}
                slotProps={{
                  primary: {
                    noWrap: true,
                    sx: { fontWeight: unread ? 700 : 400 },
                  },
                }}
              />
              {unread && <UnreadDot />}
            </ListItemButton>
          </ListItem>
        );
      })}
    </List>
  );
}
