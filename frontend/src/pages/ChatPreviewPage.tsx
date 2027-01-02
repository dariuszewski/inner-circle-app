import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import {
  Avatar,
  Box,
  CircularProgress,
  IconButton,
  Typography,
} from "@mui/material";
import { Navigate, useLocation, useNavigate } from "react-router";

import ChatConversation from "@/components/chat/ChatConversation";
import { useChatRecipient } from "@/hooks/useChatRecipient";
import { useProtectedMedia } from "@/hooks/useProtectedMedia";
import { useAuth } from "@/providers/useAuth";

export default function ChatPreviewPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { recipient, isLoading } = useChatRecipient();
  const imageUrl = useProtectedMedia(recipient?.profile_image_url);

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
        {recipient && (
          <>
            <Avatar src={imageUrl ?? undefined} alt={recipient.username}>
              {recipient.username.slice(0, 1).toUpperCase()}
            </Avatar>
            <Typography component="h1" variant="h6" noWrap>
              {recipient.username}
            </Typography>
          </>
        )}
      </Box>
      {recipient ? (
        <ChatConversation
          key={recipient.id}
          target={{ kind: "users", id: recipient.id }}
        />
      ) : isLoading ? (
        <Box sx={{ display: "flex", justifyContent: "center", py: 4 }}>
          <CircularProgress aria-label="Loading chat" />
        </Box>
      ) : (
        <Typography
          sx={{
            color: "grey.400",
            textAlign: "center",
            py: 4,
          }}
        >
          This chat isn&apos;t available.
        </Typography>
      )}
    </Box>
  );
}
