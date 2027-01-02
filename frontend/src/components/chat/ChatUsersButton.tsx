import SearchIcon from "@mui/icons-material/Search";
import SendOutlinedIcon from "@mui/icons-material/SendOutlined";
import {
  Alert,
  Avatar,
  Badge,
  Box,
  Button,
  CircularProgress,
  IconButton,
  InputAdornment,
  List,
  ListItem,
  ListItemButton,
  Popover,
  Tab,
  Tabs,
  TextField,
  Typography,
} from "@mui/material";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router";

import { getChatContacts } from "@/api/chat";
import ChatGroupsList from "@/components/chat/ChatGroupsList";
import UnreadDot from "@/components/chat/UnreadDot";
import { useProtectedMedia } from "@/hooks/useProtectedMedia";
import { useChat } from "@/providers/chat-context";
import { useAuth } from "@/providers/useAuth";
import { chatPath, chatPreviewState, groupChatPath } from "@/types/chat";
import type { UserResponsePublic } from "@/types/userResponse";

function ChatContactItem({
  contact,
  unread,
  onSelect,
}: {
  contact: UserResponsePublic;
  unread: boolean;
  onSelect: (contact: UserResponsePublic) => void;
}) {
  const imageUrl = useProtectedMedia(contact.profile_image_url);

  return (
    <ListItem disablePadding>
      <ListItemButton
        onClick={() => onSelect(contact)}
        sx={{
          gap: 1.5,
          px: 1,
          borderRadius: 1,
          "&:hover": { backgroundColor: "grey.800" },
        }}
      >
        <Avatar src={imageUrl ?? undefined} alt={contact.username}>
          {contact.username.slice(0, 1).toUpperCase()}
        </Avatar>
        <Typography noWrap sx={{ fontWeight: unread ? 700 : 400 }}>
          {contact.username}
        </Typography>
        {unread && <UnreadDot />}
      </ListItemButton>
    </ListItem>
  );
}

function ChatUsersList({
  onSelect,
}: {
  onSelect: (contact: UserResponsePublic) => void;
}) {
  const { accessToken } = useAuth();
  const { unread } = useChat();
  const [search, setSearch] = useState("");
  const [contacts, setContacts] = useState<UserResponsePublic[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!accessToken) return;

    const controller = new AbortController();
    getChatContacts(accessToken, controller.signal)
      .then((loaded) => {
        setContacts(loaded);
        setFailed(false);
      })
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true);
      });

    return () => controller.abort();
  }, [accessToken, attempt]);

  const matches = contacts?.filter((contact) =>
    contact.username.toLowerCase().includes(search.trim().toLowerCase()),
  );

  function renderContacts() {
    if (!matches) {
      if (failed) {
        return (
          <Alert
            severity="error"
            sx={{ mt: 2 }}
            action={
              <Button
                color="inherit"
                size="small"
                onClick={() => {
                  setFailed(false);
                  setAttempt((count) => count + 1);
                }}
              >
                Retry
              </Button>
            }
          >
            Couldn't load users.
          </Alert>
        );
      }
      return (
        <Box sx={{ display: "flex", justifyContent: "center", mt: 2 }}>
          <CircularProgress size={24} aria-label="Loading users" />
        </Box>
      );
    }

    if (!matches.length) {
      return (
        <Typography color="text.secondary" sx={{ mt: 2 }}>
          {contacts?.length
            ? "No users found"
            : "Share a collection with someone to start chatting."}
        </Typography>
      );
    }

    return (
      <List aria-label="Chat users">
        {matches.map((contact) => (
          <ChatContactItem
            key={contact.id}
            contact={contact}
            unread={unread.user_ids.includes(contact.id)}
            onSelect={onSelect}
          />
        ))}
      </List>
    );
  }

  return (
    <>
      <TextField
        autoFocus
        fullWidth
        size="small"
        label="Search username"
        value={search}
        onChange={(event) => setSearch(event.target.value)}
        slotProps={{
          input: {
            startAdornment: (
              <InputAdornment position="start">
                <SearchIcon fontSize="small" />
              </InputAdornment>
            ),
          },
        }}
      />
      {renderContacts()}
    </>
  );
}

function ChatPicker({
  onSelectUser,
  onSelectGroup,
}: {
  onSelectUser: (contact: UserResponsePublic) => void;
  onSelectGroup: (collectionId: number) => void;
}) {
  const [tab, setTab] = useState<"people" | "groups">("people");
  const { unread } = useChat();

  return (
    <Box sx={{ p: 2, width: 300, maxWidth: "calc(100vw - 32px)" }}>
      <Typography variant="h6">Chats</Typography>
      <Tabs
        variant="fullWidth"
        value={tab}
        onChange={(_, value) => setTab(value)}
        sx={{ mb: 1.5 }}
      >
        <Tab
          value="people"
          label={
            <Badge
              variant="dot"
              color="primary"
              invisible={!unread.user_ids.length}
            >
              People
            </Badge>
          }
        />
        <Tab
          value="groups"
          label={
            <Badge
              variant="dot"
              color="primary"
              invisible={!unread.collection_ids.length}
            >
              Groups
            </Badge>
          }
        />
      </Tabs>
      {tab === "people" ? (
        <ChatUsersList onSelect={onSelectUser} />
      ) : (
        <ChatGroupsList onSelect={onSelectGroup} />
      )}
    </Box>
  );
}

export default function ChatUsersButton() {
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const navigate = useNavigate();
  const { unread } = useChat();

  function openChat(contact: UserResponsePublic) {
    setAnchor(null);
    navigate(chatPath(contact), { state: chatPreviewState(contact) });
  }

  function openGroupChat(collectionId: number) {
    setAnchor(null);
    navigate(groupChatPath(collectionId));
  }

  return (
    <>
      <IconButton
        edge="end"
        aria-label="Open chat"
        aria-haspopup="dialog"
        aria-expanded={Boolean(anchor)}
        onClick={(event) => setAnchor(event.currentTarget)}
      >
        <Badge
          variant="dot"
          color="primary"
          invisible={!unread.user_ids.length && !unread.collection_ids.length}
        >
          <SendOutlinedIcon />
        </Badge>
      </IconButton>
      <Popover
        open={Boolean(anchor)}
        anchorEl={anchor}
        onClose={() => setAnchor(null)}
        anchorOrigin={{ vertical: "bottom", horizontal: "right" }}
        transformOrigin={{ vertical: "top", horizontal: "right" }}
        slotProps={{
          paper: {
            role: "dialog",
            "aria-label": "Chats",
            sx: {
              backgroundColor: "grey.900",
              backgroundImage: "none",
              color: "common.white",
            },
          },
        }}
      >
        {anchor && (
          <ChatPicker onSelectUser={openChat} onSelectGroup={openGroupChat} />
        )}
      </Popover>
    </>
  );
}
