import SendOutlinedIcon from "@mui/icons-material/SendOutlined";
import IconButton from "@mui/material/IconButton";
import { useNavigate } from "react-router";

import { useAuth } from "@/providers/useAuth";
import { chatPath, chatPreviewState, type ChatRecipient } from "@/types/chat";

export default function ChatUserButton({ user }: { user: ChatRecipient }) {
  const navigate = useNavigate();
  const { user: currentUser } = useAuth();

  if (user.id === currentUser?.id) return null;

  return (
    <IconButton
      aria-label={`Chat with ${user.username}`}
      size="small"
      sx={{ flexShrink: 0 }}
      onClick={() =>
        navigate(chatPath(user), { state: chatPreviewState(user) })
      }
    >
      <SendOutlinedIcon fontSize="small" />
    </IconButton>
  );
}
