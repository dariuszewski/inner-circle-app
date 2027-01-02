import SendIcon from "@mui/icons-material/Send";
import Alert from "@mui/material/Alert";
import Avatar from "@mui/material/Avatar";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import CircularProgress from "@mui/material/CircularProgress";
import IconButton from "@mui/material/IconButton";
import { keyframes } from "@mui/material/styles";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { type SubmitEvent, useEffect, useRef, useState } from "react";

import { ApiError } from "@/api/client";
import { useConversation } from "@/hooks/useConversation";
import { useProtectedMedia } from "@/hooks/useProtectedMedia";
import { useAuth } from "@/providers/useAuth";
import type { ChatTarget } from "@/types/chat";

const slideFromLeft = keyframes`
  from { opacity: 0; transform: translateX(-100%); }
  to { opacity: 1; transform: translateX(0); }
`;

const slideFromRight = keyframes`
  from { opacity: 0; transform: translateX(100%); }
  to { opacity: 1; transform: translateX(0); }
`;

function formatDay(date: Date) {
  const today = new Date();
  const yesterday = new Date(today);
  yesterday.setDate(today.getDate() - 1);

  if (date.toDateString() === today.toDateString()) return "Today";
  if (date.toDateString() === yesterday.toDateString()) return "Yesterday";
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(
    date,
  );
}

function formatTime(date: Date) {
  return new Intl.DateTimeFormat(undefined, { timeStyle: "short" }).format(
    date,
  );
}

function SenderAvatar({
  name,
  imageUrl,
}: {
  name: string | null;
  imageUrl: string | null;
}) {
  const src = useProtectedMedia(imageUrl);

  return (
    <Avatar
      src={src ?? undefined}
      alt={name ?? "Former member"}
      sx={{ width: 32, height: 32 }}
    >
      {name?.slice(0, 1).toUpperCase()}
    </Avatar>
  );
}

export default function ChatConversation({ target }: { target: ChatTarget }) {
  const { user } = useAuth();
  const { history, loadFailed, reload, loadOlder, send } =
    useConversation(target);
  const [draft, setDraft] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [sendError, setSendError] = useState<Error | null>(null);
  const [olderFailed, setOlderFailed] = useState(false);
  const formRef = useRef<HTMLFormElement>(null);
  const messages = history?.messages ?? [];
  const newestId = messages.at(-1)?.id;
  // sending again can't help when the server says it isn't allowed
  const refused = sendError instanceof ApiError && sendError.status === 403;

  useEffect(() => {
    if (newestId !== undefined) {
      formRef.current?.scrollIntoView?.({ block: "end", behavior: "smooth" });
    }
  }, [newestId]);

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = draft.trim();
    if (!text || isSending) return;

    setIsSending(true);
    setSendError(null);
    try {
      await send(text);
      setDraft("");
    } catch (error) {
      setSendError(error as Error);
    } finally {
      setIsSending(false);
    }
  }

  async function handleLoadOlder() {
    setOlderFailed(false);
    try {
      await loadOlder();
    } catch {
      setOlderFailed(true);
    }
  }

  if (!history) {
    return loadFailed ? (
      <Alert
        severity="error"
        variant="outlined"
        sx={{ mt: 4 }}
        action={
          <Button color="inherit" size="small" onClick={reload}>
            Retry
          </Button>
        }
      >
        Couldn&apos;t load messages.
      </Alert>
    ) : (
      <Box sx={{ display: "flex", justifyContent: "center", py: 4 }}>
        <CircularProgress aria-label="Loading messages" />
      </Box>
    );
  }

  return (
    <>
      <Box sx={{ flex: 1, display: "flex", flexDirection: "column", py: 4 }}>
        {history.has_more && (
          <Button size="small" onClick={() => void handleLoadOlder()}>
            {olderFailed ? "Couldn't load. Try again" : "Load older messages"}
          </Button>
        )}
        <Box
          component="ul"
          aria-label="Messages"
          aria-live="polite"
          sx={{
            display: "flex",
            flex: 1,
            flexDirection: "column",
            justifyContent: "flex-end",
            gap: 2,
            listStyle: "none",
            m: 0,
            p: 0,
            pt: 3,
            // keeps sliding messages from causing a horizontal scrollbar
            overflowX: "clip",
          }}
        >
          {messages.length === 0 && (
            <Typography
              component="li"
              color="grey.400"
              sx={{ my: "auto", textAlign: "center" }}
            >
              No messages yet. Say hi!
            </Typography>
          )}
          {messages.map((message, index) => {
            const own = message.sender_id === user?.id;
            const sentAt = new Date(message.created_at);
            const previous = messages[index - 1];

            return (
              <Box
                component="li"
                key={message.id}
                sx={{ display: "flex", flexDirection: "column" }}
              >
                {sentAt.toDateString() !==
                  (previous &&
                    new Date(previous.created_at).toDateString()) && (
                  <Typography
                    variant="caption"
                    color="grey.400"
                    sx={{ alignSelf: "center", mb: 1 }}
                  >
                    {formatDay(sentAt)}
                  </Typography>
                )}
                <Box
                  sx={{
                    display: "flex",
                    flexDirection: "column",
                    alignItems: own ? "flex-end" : "flex-start",
                    alignSelf: own ? "flex-end" : "flex-start",
                    maxWidth: "85%",
                    animation: `${own ? slideFromRight : slideFromLeft} 300ms ease-out both`,
                    "@media (prefers-reduced-motion: reduce)": {
                      animation: "none",
                    },
                  }}
                >
                  {/* inset by the avatar width plus the gap */}
                  <Typography variant="caption" color="grey.500" sx={{ mx: 5 }}>
                    {own ? "You" : (message.sender_username ?? "Former member")}
                    {" - "}
                    <time dateTime={sentAt.toISOString()}>
                      {formatTime(sentAt)}
                    </time>
                  </Typography>
                  <Box
                    sx={{
                      display: "flex",
                      flexDirection: own ? "row-reverse" : "row",
                      alignItems: "center",
                      gap: 1,
                      maxWidth: "100%",
                    }}
                  >
                    <SenderAvatar
                      name={message.sender_username}
                      imageUrl={message.sender_profile_image_url}
                    />
                    <Typography
                      sx={{
                        minWidth: 0,
                        p: 1.5,
                        borderRadius: 2,
                        backgroundColor: own ? "primary.dark" : "grey.800",
                        color: own ? "primary.contrastText" : "common.white",
                        overflowWrap: "anywhere",
                        whiteSpace: "pre-wrap",
                      }}
                    >
                      {message.content}
                    </Typography>
                  </Box>
                </Box>
              </Box>
            );
          })}
        </Box>
      </Box>
      {sendError && draft.trim() && (
        <Alert
          severity="error"
          variant="outlined"
          sx={{ mb: 1 }}
          action={
            !refused && (
              <Button
                color="inherit"
                size="small"
                onClick={() => formRef.current?.requestSubmit()}
              >
                Retry
              </Button>
            )
          }
        >
          {refused ? sendError.message : "Message not sent."}
        </Alert>
      )}
      {!history.can_send && (
        <Typography
          color="grey.400"
          variant="body2"
          sx={{ textAlign: "center" }}
        >
          You no longer share a collection, so this chat is read-only.
        </Typography>
      )}
      <Box
        component="form"
        ref={formRef}
        onSubmit={handleSubmit}
        sx={{
          display: history.can_send ? "flex" : "none",
          alignItems: "center",
          gap: 1,
        }}
      >
        <TextField
          fullWidth
          size="small"
          label="Message"
          autoComplete="off"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          slotProps={{
            htmlInput: { maxLength: 1000, readOnly: isSending },
          }}
        />
        <IconButton
          type="submit"
          color="primary"
          aria-label="Send message"
          disabled={!draft.trim() || isSending}
          // keeps the mobile keyboard open when tapping send
          onMouseDown={(event) => event.preventDefault()}
          sx={{ width: 40, height: 40 }}
        >
          {isSending ? (
            <CircularProgress size={20} aria-label="Sending message" />
          ) : (
            <SendIcon />
          )}
        </IconButton>
      </Box>
    </>
  );
}
