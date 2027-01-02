import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import GroupIcon from "@mui/icons-material/Group";
import {
  Avatar,
  Box,
  CircularProgress,
  IconButton,
  Typography,
} from "@mui/material";
import { Navigate, useLocation, useNavigate, useParams } from "react-router";

import ChatConversation from "@/components/chat/ChatConversation";
import { useCollection } from "@/hooks/useCollection";
import { useAuth } from "@/providers/useAuth";

export default function GroupChatPreviewPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { collectionId } = useParams();
  const { data, isLoading } = useCollection(collectionId);
  // The hook can still hold the previous collection right after switching.
  const collection = data?.id === Number(collectionId) ? data : null;

  if (!user) {
    return <Navigate to="/" replace />;
  }

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        minHeight: "calc(100dvh - 120px)",
        p: 2,
        textAlign: "left",
      }}
    >
      <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
        <IconButton
          edge="start"
          aria-label="Back"
          onClick={() =>
            location.key === "default" ? navigate("/collections") : navigate(-1)
          }
        >
          <ArrowBackIcon />
        </IconButton>
        {collection && (
          <>
            <Avatar>
              <GroupIcon />
            </Avatar>
            <Box sx={{ minWidth: 0 }}>
              <Typography component="h1" variant="h6" noWrap>
                {collection.name}
              </Typography>
              <Typography color="grey.400" variant="body2">
                {collection.members_count}{" "}
                {collection.members_count === 1 ? "member" : "members"}
              </Typography>
            </Box>
          </>
        )}
      </Box>
      {collection ? (
        <ChatConversation
          key={collection.id}
          target={{ kind: "collections", id: collection.id }}
        />
      ) : isLoading || data ? (
        <Box sx={{ display: "flex", justifyContent: "center", py: 4 }}>
          <CircularProgress aria-label="Loading chat" />
        </Box>
      ) : (
        <Typography color="grey.400" sx={{ py: 4, textAlign: "center" }}>
          This chat isn&apos;t available.
        </Typography>
      )}
    </Box>
  );
}
